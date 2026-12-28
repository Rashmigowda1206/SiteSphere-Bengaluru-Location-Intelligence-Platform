"""Dataset Ingestion & Validation Pipeline (CSV, XLSX, GeoJSON, Shapefile ZIP).

Enforces strict Bengaluru geographical validation, CRS detection/reprojection,
duplicate detection, missing value reporting, invalid geometry checks, and full
provenance logging in `datasets` and `dataset_import_history`.
"""
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import json
import shutil
import tempfile
import zipfile
import geopandas as gpd
import pandas as pd
from shapely.geometry import Point, shape
from shapely.validation import make_valid
from sqlalchemy.orm import Session

from app.core.bengaluru import (
    CRS_WGS84,
    is_within_bengaluru,
    infer_zone,
)
from app.core.config import settings
from app.geospatial.spatial_ops import point_in_ward_join
from app.models import (
    BusinessCategory,
    BusinessLocation,
    CompetitorLocation,
    Dataset,
    DatasetImportHistory,
    Neighbourhood,
    PurchasingRecord,
    StoreLocation,
)

SUPPORTED_EXTENSIONS = {".csv", ".xlsx", ".xls", ".geojson", ".json", ".zip"}


def _detect_lat_lon_columns(cols: List[str]) -> Tuple[Optional[str], Optional[str]]:
    low_map = {c.lower().strip(): c for c in cols}
    lat_cands = ["latitude", "lat", "y", "centroid_lat", "lat_deg"]
    lon_cands = ["longitude", "lon", "lng", "long", "x", "centroid_lon", "lon_deg"]
    lat_col = next((low_map[k] for k in lat_cands if k in low_map), None)
    lon_col = next((low_map[k] for k in lon_cands if k in low_map), None)
    return lat_col, lon_col


def _read_tabular_or_spatial(file_path: Path, ext: str) -> Tuple[pd.DataFrame, Optional[gpd.GeoDataFrame], str]:
    """Read CSV, XLSX, GeoJSON, or Shapefile ZIP and detect CRS."""
    detected_crs = "EPSG:4326 (assumed WGS84)"
    if ext == ".csv":
        df = pd.read_csv(file_path, encoding="utf-8-sig")
        return df, None, detected_crs
    if ext in (".xlsx", ".xls"):
        df = pd.read_excel(file_path)
        return df, None, detected_crs
    if ext in (".geojson", ".json"):
        gdf = gpd.read_file(file_path)
        if gdf.crs is not None:
            detected_crs = str(gdf.crs)
            if str(gdf.crs) != CRS_WGS84:
                gdf = gdf.to_crs(CRS_WGS84)
        else:
            gdf = gdf.set_crs(CRS_WGS84)
        df = pd.DataFrame(gdf.drop(columns=["geometry"], errors="ignore"))
        return df, gdf, detected_crs
    if ext == ".zip":
        with tempfile.TemporaryDirectory() as tmpdir:
            with zipfile.ZipFile(file_path, "r") as zf:
                zf.extractall(tmpdir)
            shp_files = list(Path(tmpdir).rglob("*.shp"))
            if not shp_files:
                raise ValueError("ZIP archive does not contain a .shp shapefile.")
            gdf = gpd.read_file(shp_files[0])
            if gdf.crs is not None:
                detected_crs = str(gdf.crs)
                if str(gdf.crs) != CRS_WGS84:
                    gdf = gdf.to_crs(CRS_WGS84)
            else:
                gdf = gdf.set_crs(CRS_WGS84)
            df = pd.DataFrame(gdf.drop(columns=["geometry"], errors="ignore"))
            return df, gdf, detected_crs
    raise ValueError(f"Unsupported file format: {ext}")


def inspect_and_import_dataset(
    db: Session,
    file_path: Path,
    original_filename: str,
    name: str,
    category: str,
    data_classification: str,
    source_name: str,
    dataset_vintage: str,
    licence: Optional[str] = None,
    description: Optional[str] = None,
    column_mapping: Optional[Dict[str, str]] = None,
    uploaded_by: Optional[int] = None,
    commit_records: bool = True,
) -> Dict[str, Any]:
    """Validate uploaded file strictly against Bengaluru bbox and optionally ingest records."""
    ext = Path(original_filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported extension '{ext}'. Allowed: CSV, XLSX, GeoJSON, Shapefile ZIP.")

    fmt_map = {".csv": "CSV", ".xlsx": "XLSX", ".xls": "XLSX", ".geojson": "GEOJSON", ".json": "GEOJSON", ".zip": "SHAPEFILE_ZIP"}
    df, gdf, detected_crs = _read_tabular_or_spatial(file_path, ext)

    total_rows = len(df)
    missing_values_count = int(df.isna().sum().sum())
    duplicates_count = int(df.duplicated().sum())
    invalid_geom_count = 0
    outside_blr_count = 0
    valid_rows = 0

    cmap = column_mapping or {}
    auto_lat, auto_lon = _detect_lat_lon_columns(list(df.columns))
    lat_col = cmap.get("latitude") or auto_lat
    lon_col = cmap.get("longitude") or auto_lon
    name_col = cmap.get("name") or next((c for c in df.columns if c.lower().strip() in ("name", "store_name", "business_name", "title", "ward_name", "locality")), None)
    cat_col = cmap.get("category") or next((c for c in df.columns if c.lower().strip() in ("category", "category_slug", "type", "business_type")), None)
    sales_col = cmap.get("sales") or next((c for c in df.columns if "sales" in c.lower() or "revenue" in c.lower()), None)
    period_col = cmap.get("period") or next((c for c in df.columns if "period" in c.lower() or "date" in c.lower() or "month" in c.lower()), None)

    valid_points: List[Tuple[int, float, float]] = []
    if gdf is not None:
        for idx, geom in enumerate(gdf.geometry):
            if geom is None or geom.is_empty:
                invalid_geom_count += 1
                continue
            if not geom.is_valid:
                geom = make_valid(geom)
                invalid_geom_count += 1
            pt = geom if isinstance(geom, Point) else geom.representative_point()
            la, lo = float(pt.y), float(pt.x)
            if not is_within_bengaluru(la, lo):
                outside_blr_count += 1
                continue
            valid_points.append((idx, la, lo))
        valid_rows = len(valid_points)
    elif lat_col and lon_col and lat_col in df.columns and lon_col in df.columns:
        for idx, row in df.iterrows():
            try:
                la = float(row[lat_col])
                lo = float(row[lon_col])
            except (TypeError, ValueError):
                invalid_geom_count += 1
                continue
            if pd.isna(la) or pd.isna(lo):
                invalid_geom_count += 1
                continue
            if not is_within_bengaluru(la, lo):
                outside_blr_count += 1
                continue
            valid_points.append((idx, la, lo))
        valid_rows = len(valid_points)
    else:
        # Non-spatial tabular file (e.g., purchasing/sales summary without coords)
        valid_rows = total_rows - duplicates_count

    rejected_rows = max(0, total_rows - valid_rows)
    quality_score = round(max(0.0, min(100.0, (valid_rows / max(total_rows, 1)) * 100.0 - min(duplicates_count, 20) * 0.25)), 1)

    preview_rows = df.head(8).fillna("").astype(str).to_dict(orient="records")
    validation_summary = {
        "detected_crs": detected_crs,
        "columns": list(df.columns),
        "auto_detected_mapping": {
            "latitude": lat_col,
            "longitude": lon_col,
            "name": name_col,
            "category": cat_col,
            "sales": sales_col,
            "period": period_col,
        },
        "total_rows": total_rows,
        "valid_rows": valid_rows,
        "rejected_rows": rejected_rows,
        "duplicates_found": duplicates_count,
        "missing_values_found": missing_values_count,
        "invalid_geometries_found": invalid_geom_count,
        "outside_bengaluru_rejected": outside_blr_count,
        "preview_rows": preview_rows,
        "bengaluru_boundary_check": "PASSED" if outside_blr_count == 0 else f"FILTERED {outside_blr_count} out-of-Bengaluru rows",
    }

    if not commit_records:
        return {"validation_summary": validation_summary, "quality_score": quality_score, "status": "preview"}

    # Copy uploaded file to persistent uploads directory
    uploads_dir = Path(settings.UPLOAD_DIR)
    uploads_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dest_path = uploads_dir / f"{ts}_{Path(original_filename).name}"
    shutil.copy2(file_path, dest_path)

    ds = Dataset(
        name=name,
        description=description or f"User-uploaded {fmt_map[ext]} dataset for Bengaluru ({category}).",
        file_name=original_filename,
        file_format=fmt_map[ext],
        file_path=str(dest_path),
        category=category,
        data_classification=data_classification,
        source_name=source_name,
        dataset_vintage=dataset_vintage,
        licence=licence or "User-provided",
        crs=CRS_WGS84,
        record_count=total_rows,
        valid_record_count=valid_rows,
        rejected_record_count=rejected_rows,
        quality_score=quality_score,
        validation_summary=validation_summary,
        column_mapping={"latitude": lat_col, "longitude": lon_col, "name": name_col, "category": cat_col, "sales": sales_col, "period": period_col},
        processing_method="Validated via SiteSphere ingestion pipeline; out-of-Bengaluru coordinates rejected; reprojected to EPSG:4326.",
        limitations="User-uploaded dataset. Verify accuracy and provenance before strategic investment decisions.",
        is_system_dataset=False,
        status="active",
        uploaded_by=uploaded_by,
    )
    db.add(ds)
    db.flush()

    ingested_count = 0
    if valid_points and category in ("competitors", "business_pois", "stores"):
        wards = [(w.id, w.zone, w.geometry_geojson) for w in db.query(Neighbourhood).all() if w.geometry_geojson]
        nbhd_ids = point_in_ward_join([(la, lo) for _, la, lo in valid_points], wards)
        valid_cats = {c.slug for c in db.query(BusinessCategory).all()}
        default_cat = "other_retail" if "other_retail" in valid_cats else next(iter(valid_cats), "supermarket")

        for (idx, la, lo), nid in zip(valid_points, nbhd_ids):
            row = df.iloc[idx]
            item_name = str(row[name_col])[:200] if name_col and pd.notna(row[name_col]) else f"Uploaded Site {idx + 1}"
            raw_cat = str(row[cat_col]).lower().strip().replace(" ", "_") if cat_col and pd.notna(row[cat_col]) else default_cat
            cat_slug = raw_cat if raw_cat in valid_cats else default_cat
            zone = infer_zone(item_name, la, lo)
            ext_id = f"upload:{ds.id}:{idx}"

            if category == "stores":
                rev = None
                if sales_col and pd.notna(row[sales_col]):
                    try:
                        rev = float(row[sales_col])
                    except (TypeError, ValueError):
                        rev = None
                db.add(StoreLocation(
                    store_code=f"USR-{ds.id}-{idx}",
                    name=item_name,
                    category_slug=cat_slug,
                    neighbourhood_id=nid,
                    latitude=la,
                    longitude=lo,
                    monthly_revenue_inr=rev,
                    source_name=source_name,
                    data_classification=data_classification,
                ))
            elif category == "competitors":
                db.add(CompetitorLocation(
                    external_id=ext_id,
                    name=item_name,
                    category_slug=cat_slug,
                    neighbourhood_id=nid,
                    zone=zone,
                    latitude=la,
                    longitude=lo,
                    verification_status="user_uploaded",
                    source_name=source_name,
                    data_classification=data_classification,
                ))
            else:
                db.add(BusinessLocation(
                    external_id=ext_id,
                    name=item_name,
                    category_slug=cat_slug,
                    neighbourhood_id=nid,
                    zone=zone,
                    latitude=la,
                    longitude=lo,
                    is_verified=True,
                    source_name=source_name,
                    data_classification=data_classification,
                ))
            ingested_count += 1
    elif category == "sales" and sales_col and sales_col in df.columns:
        nbhd_by_name = {w.name.lower(): w.id for w in db.query(Neighbourhood).all()}
        for idx, row in df.iterrows():
            try:
                sales_val = float(row[sales_col])
            except (TypeError, ValueError):
                continue
            p_start = str(row[period_col])[:20] if period_col and pd.notna(row[period_col]) else dataset_vintage
            nid = None
            if name_col and pd.notna(row[name_col]):
                nid = nbhd_by_name.get(str(row[name_col]).strip().lower())
            db.add(PurchasingRecord(
                neighbourhood_id=nid,
                period_start=p_start,
                period_end=p_start,
                total_sales_inr=sales_val,
                source_name=source_name,
                dataset_id=ds.id,
                data_classification=data_classification,
            ))
            ingested_count += 1

    log = DatasetImportHistory(
        dataset_id=ds.id,
        action="imported",
        status="warning" if (outside_blr_count > 0 or invalid_geom_count > 0) else "success",
        rows_processed=total_rows,
        rows_accepted=valid_rows,
        rows_rejected=rejected_rows,
        duplicates_found=duplicates_count,
        missing_values_found=missing_values_count,
        invalid_geometries_found=invalid_geom_count,
        outside_bengaluru_rejected=outside_blr_count,
        log_details={"ingested_into_domain_table": ingested_count, "category": category, "crs": detected_crs},
        performed_by=uploaded_by,
    )
    db.add(log)
    db.commit()
    db.refresh(ds)

    return {
        "dataset_id": ds.id,
        "name": ds.name,
        "status": ds.status,
        "quality_score": quality_score,
        "ingested_records": ingested_count,
        "validation_summary": validation_summary,
    }
