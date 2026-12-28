"""Demographics, Market Analysis, Competition Intelligence, Demand Analysis & ML endpoints."""
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.bengaluru import LOCATION_LABEL, ZONE_NAMES
from app.core.deps import require_roles
from app.database.session import get_db
from app.geospatial.spatial_ops import utm_distance_km
from app.machine_learning.pipeline import run_and_persist_dbscan_competitors, train_kmeans_segmentation
from app.models import (
    AccessibilityMetric,
    BusinessCategory,
    BusinessLocation,
    CompetitorLocation,
    DemandIndicator,
    DemographicRecord,
    IncomeIndicator,
    ModelMetric,
    ModelRegistry,
    Neighbourhood,
    PopulationRecord,
    SuitabilityScore,
    User,
)

router = APIRouter(tags=["Analytics"])


# ---------------------------------------------------------------------------
# DEMOGRAPHICS
# ---------------------------------------------------------------------------
@router.get("/demographics")
def get_demographics(zone: Optional[str] = Query(default=None), db: Session = Depends(get_db)):
    nq = db.query(Neighbourhood)
    if zone and zone != "All":
        nq = nq.filter(Neighbourhood.zone == zone)
    nbhds = nq.all()
    ids = [n.id for n in nbhds]

    p11_map = {p.neighbourhood_id: p for p in db.query(PopulationRecord).filter(PopulationRecord.neighbourhood_id.in_(ids), PopulationRecord.reference_year == 2011).all()}
    p01_map = {p.neighbourhood_id: p for p in db.query(PopulationRecord).filter(PopulationRecord.neighbourhood_id.in_(ids), PopulationRecord.reference_year == 2001).all()}
    dm_map = {d.neighbourhood_id: d for d in db.query(DemographicRecord).filter(DemographicRecord.neighbourhood_id.in_(ids)).all()}
    inc_map = {i.neighbourhood_id: i for i in db.query(IncomeIndicator).filter(IncomeIndicator.neighbourhood_id.in_(ids)).all()}

    items = []
    for n in nbhds:
        p11 = p11_map.get(n.id)
        p01 = p01_map.get(n.id)
        dm = dm_map.get(n.id)
        inc = inc_map.get(n.id)
        growth = round(((p11.total_population - p01.total_population) / max(p01.total_population, 1)) * 100.0, 1) if (p11 and p01 and p01.total_population) else None
        items.append({
            "neighbourhood_id": n.id,
            "name": n.name,
            "ward_no": n.ward_no,
            "zone": n.zone,
            "area_sq_km": round(n.area_sq_km, 2),
            "population_2011": p11.total_population if p11 else None,
            "population_2001": p01.total_population if p01 else None,
            "growth_2001_2011_pct": growth,
            "households_2011": p11.households if p11 else None,
            "avg_household_size": p11.avg_household_size if p11 else None,
            "density_2011": round(p11.population_density_per_sq_km, 0) if p11 and p11.population_density_per_sq_km else None,
            "sex_ratio_2001": dm.sex_ratio_f_per_1000_m if dm else None,
            "sc_share_pct": dm.sc_share_pct if dm else None,
            "st_share_pct": dm.st_share_pct if dm else None,
            "residential_concentration_index": dm.residential_concentration_index if dm else None,
            "purchasing_power_proxy": inc.purchasing_power_proxy_score if inc else None,
            "affluence_tier": inc.estimated_affluence_tier if inc else None,
            "median_income_inr": None,
            "vintage_label": p11.vintage_label if p11 else "Unavailable",
        })
    items.sort(key=lambda r: r["density_2011"] or 0, reverse=True)

    tot_11 = sum(i["population_2011"] or 0 for i in items)
    tot_01 = sum(i["population_2001"] or 0 for i in items)
    tot_hh = sum(i["households_2011"] or 0 for i in items)
    tot_area = sum(i["area_sq_km"] for i in items)

    return {
        "location_label": LOCATION_LABEL,
        "vintage_disclosure": "Population and household figures are historical Census 2011 (with Census 2001 baseline for decadal growth & sex ratio). Not current 2026 population. Age pyramids, ward literacy, and household assets are explicitly unavailable in this extract rather than fabricated.",
        "summary": {
            "total_population_2011": tot_11,
            "total_population_2001": tot_01,
            "decadal_growth_pct": round(((tot_11 - tot_01) / max(tot_01, 1)) * 100.0, 1) if tot_01 else 0.0,
            "total_households_2011": tot_hh,
            "avg_household_size": round(tot_11 / max(tot_hh, 1), 2) if tot_hh else 0.0,
            "mean_density_per_sq_km": round(tot_11 / max(tot_area, 0.1), 0) if tot_area else 0.0,
            "total_wards": len(items),
        },
        "unavailable_fields": [
            "Age distribution (requires Census Table C-14 / licensed microdata)",
            "Ward-level household assets (requires Census HH-14 upload)",
            "Actual median household income in INR (proxy index 0–100 provided instead)",
        ],
        "items": items,
    }


@router.get("/demographics/population")
def get_population_by_zone(db: Session = Depends(get_db)):
    nbhds = db.query(Neighbourhood).all()
    p11 = {p.neighbourhood_id: p for p in db.query(PopulationRecord).filter_by(reference_year=2011).all()}
    p01 = {p.neighbourhood_id: p for p in db.query(PopulationRecord).filter_by(reference_year=2001).all()}
    zones = []
    for z in ZONE_NAMES:
        zn = [n for n in nbhds if n.zone == z]
        pop11 = sum(p11[n.id].total_population for n in zn if n.id in p11)
        pop01 = sum(p01[n.id].total_population for n in zn if n.id in p01)
        hh11 = sum((p11[n.id].households or 0) for n in zn if n.id in p11)
        area = sum(n.area_sq_km for n in zn)
        zones.append({
            "zone": z, "wards": len(zn), "area_sq_km": round(area, 2),
            "population_2011": pop11, "population_2001": pop01,
            "households_2011": hh11,
            "density_2011": round(pop11 / max(area, 0.1), 0),
            "growth_pct": round(((pop11 - pop01) / max(pop01, 1)) * 100.0, 1) if pop01 else 0.0,
        })
    return {"vintage": "Census 2011 & 2001 (Historical)", "zones": zones}


# ---------------------------------------------------------------------------
# MARKET ANALYSIS
# ---------------------------------------------------------------------------
@router.get("/market/analysis")
def get_market_analysis(zone: Optional[str] = Query(default=None), db: Session = Depends(get_db)):
    nq = db.query(Neighbourhood)
    if zone and zone != "All":
        nq = nq.filter(Neighbourhood.zone == zone)
    nbhds = nq.all()
    ids = [n.id for n in nbhds]

    biz_cnt = dict(db.query(BusinessLocation.neighbourhood_id, func.count(BusinessLocation.id)).filter(BusinessLocation.neighbourhood_id.in_(ids)).group_by(BusinessLocation.neighbourhood_id).all())
    comp_cnt = dict(db.query(CompetitorLocation.neighbourhood_id, func.count(CompetitorLocation.id)).filter(CompetitorLocation.neighbourhood_id.in_(ids)).group_by(CompetitorLocation.neighbourhood_id).all())
    mall_cnt = dict(db.query(BusinessLocation.neighbourhood_id, func.count(BusinessLocation.id)).filter(BusinessLocation.neighbourhood_id.in_(ids), BusinessLocation.is_shopping_centre.is_(True)).group_by(BusinessLocation.neighbourhood_id).all())
    p11 = {p.neighbourhood_id: p for p in db.query(PopulationRecord).filter(PopulationRecord.neighbourhood_id.in_(ids), PopulationRecord.reference_year == 2011).all()}
    sc_map = {s.neighbourhood_id: s for s in db.query(SuitabilityScore).filter(SuitabilityScore.neighbourhood_id.in_(ids), SuitabilityScore.category_slug == "all_retail").all()}
    dem_map = {d.neighbourhood_id: d for d in db.query(DemandIndicator).filter(DemandIndicator.neighbourhood_id.in_(ids), DemandIndicator.category_slug == "all_retail").all()}

    segments: Dict[str, int] = {}
    items = []
    for n in nbhds:
        b = int(biz_cnt.get(n.id, 0))
        c = int(comp_cnt.get(n.id, 0))
        area = max(n.area_sq_km, 0.1)
        sc = sc_map.get(n.id)
        dm = dem_map.get(n.id)
        pr = p11.get(n.id)
        seg = sc.market_segment if sc and sc.market_segment else "Unassigned"
        segments[seg] = segments.get(seg, 0) + 1
        items.append({
            "neighbourhood_id": n.id,
            "name": n.name,
            "zone": n.zone,
            "area_sq_km": round(n.area_sq_km, 2),
            "population_density_2011": round(pr.population_density_per_sq_km or 0, 0) if pr else 0,
            "retail_poi_count": b,
            "competitor_count": c,
            "shopping_centres": int(mall_cnt.get(n.id, 0)),
            "business_density": round(b / area, 2),
            "competitor_density": round(c / area, 2),
            "saturation_score": round(100.0 - sc.competition_opportunity_score, 1) if sc else 0,
            "demand_gap_score": round(dm.demand_gap_score, 1) if dm else 0,
            "estimated_demand": round(dm.estimated_demand_score, 1) if dm else 0,
            "suitability_score": round(sc.total_score, 1) if sc else 0,
            "market_segment": seg,
        })

    # Category retail distribution across Bengaluru
    cat_dist = [
        {"category_slug": slug, "count": cnt}
        for slug, cnt in db.query(BusinessLocation.category_slug, func.count(BusinessLocation.id))
        .filter(BusinessLocation.neighbourhood_id.in_(ids))
        .group_by(BusinessLocation.category_slug)
        .order_by(func.count(BusinessLocation.id).desc())
        .all()
    ]
    cat_labels = {c.slug: c.name for c in db.query(BusinessCategory).all()}
    for cd in cat_dist:
        cd["name"] = cat_labels.get(cd["category_slug"], cd["category_slug"])

    items.sort(key=lambda x: x["demand_gap_score"], reverse=True)
    return {
        "location_label": LOCATION_LABEL,
        "segments": [{"segment": k, "count": v} for k, v in sorted(segments.items(), key=lambda x: x[1], reverse=True)],
        "category_distribution": cat_dist,
        "items": items,
    }


# ---------------------------------------------------------------------------
# COMPETITION ANALYSIS
# ---------------------------------------------------------------------------
@router.get("/competition")
def get_competition(
    category: Optional[str] = Query(default="all_retail"),
    zone: Optional[str] = Query(default=None),
    neighbourhood_id: Optional[int] = Query(default=None),
    limit: int = Query(default=400, ge=1, le=2000),
    db: Session = Depends(get_db),
):
    q = db.query(CompetitorLocation)
    if category and category != "all_retail":
        q = q.filter(CompetitorLocation.category_slug == category)
    if zone and zone != "All":
        q = q.filter(CompetitorLocation.zone == zone)
    if neighbourhood_id:
        q = q.filter(CompetitorLocation.neighbourhood_id == neighbourhood_id)

    total = q.count()
    items = q.limit(limit).all()
    categories = db.query(BusinessCategory).order_by(BusinessCategory.name).all()
    nbhd_map = {n.id: n for n in db.query(Neighbourhood).all()}

    # Compute category counts across selection
    cq = db.query(CompetitorLocation.category_slug, func.count(CompetitorLocation.id))
    if zone and zone != "All":
        cq = cq.filter(CompetitorLocation.zone == zone)
    cat_counts = dict(cq.group_by(CompetitorLocation.category_slug).all())

    return {
        "location_label": LOCATION_LABEL,
        "total": total,
        "returned": len(items),
        "category_filter": category or "all_retail",
        "caveat": "Competitor POIs come from OpenStreetMap (crowd-mapped). Not every mapped business is guaranteed active, and coverage varies by ward. Use verification toggles after field checks.",
        "categories": [{"slug": c.slug, "name": c.name, "group": c.group_name, "competitor_count": int(cat_counts.get(c.slug, 0))} for c in categories if cat_counts.get(c.slug, 0) > 0 or c.group_name in ("Retail", "Food & Beverage", "Health & Wellness")],
        "items": [
            {
                "id": c.id, "name": c.name, "category_slug": c.category_slug, "brand": c.brand,
                "neighbourhood_id": c.neighbourhood_id,
                "neighbourhood_name": nbhd_map[c.neighbourhood_id].name if c.neighbourhood_id in nbhd_map else "Unassigned",
                "zone": c.zone, "lat": c.latitude, "lon": c.longitude,
                "cluster_id": c.cluster_id, "verification_status": c.verification_status,
                "source_name": c.source_name, "data_classification": c.data_classification,
            }
            for c in items
        ],
    }


@router.get("/competition/clusters")
def get_competitor_clusters(
    eps_meters: float = Query(default=600.0, ge=150.0, le=3000.0),
    min_samples: int = Query(default=5, ge=2, le=30),
    db: Session = Depends(get_db),
):
    rows = db.query(CompetitorLocation).filter(CompetitorLocation.cluster_id.isnot(None), CompetitorLocation.cluster_id >= 0).all()
    noise_cnt = db.query(CompetitorLocation).filter(CompetitorLocation.cluster_id == -1).count()
    cluster_groups: Dict[int, List[CompetitorLocation]] = {}
    for r in rows:
        cluster_groups.setdefault(r.cluster_id, []).append(r)

    clusters = []
    for cid, members in sorted(cluster_groups.items(), key=lambda x: len(x[1]), reverse=True)[:40]:
        avg_lat = sum(m.latitude for m in members) / len(members)
        avg_lon = sum(m.longitude for m in members) / len(members)
        zones: Dict[str, int] = {}
        cats: Dict[str, int] = {}
        for m in members:
            zones[m.zone or "Unknown"] = zones.get(m.zone or "Unknown", 0) + 1
            cats[m.category_slug] = cats.get(m.category_slug, 0) + 1
        top_zone = max(zones.items(), key=lambda x: x[1])[0]
        top_cat = max(cats.items(), key=lambda x: x[1])[0]
        clusters.append({
            "cluster_id": cid, "size": len(members),
            "center_lat": round(avg_lat, 5), "center_lon": round(avg_lon, 5),
            "dominant_zone": top_zone, "dominant_category": top_cat,
            "sample_names": [m.name for m in members[:5]],
        })

    return {
        "total_clustered_pois": len(rows),
        "noise_pois": noise_cnt,
        "num_clusters": len(cluster_groups),
        "method": "DBSCAN in EPSG:32643 (UTM 43N metric metres)",
        "clusters": clusters,
    }


@router.get("/competition/density")
def get_competitor_density(category: Optional[str] = Query(default="all_retail"), db: Session = Depends(get_db)):
    nbhds = db.query(Neighbourhood).all()
    cq = db.query(CompetitorLocation.neighbourhood_id, func.count(CompetitorLocation.id))
    if category and category != "all_retail":
        cq = cq.filter(CompetitorLocation.category_slug == category)
    counts = dict(cq.group_by(CompetitorLocation.neighbourhood_id).all())
    all_comps = db.query(CompetitorLocation.latitude, CompetitorLocation.longitude)
    if category and category != "all_retail":
        all_comps = all_comps.filter(CompetitorLocation.category_slug == category)
    comp_pts = all_comps.all()

    items = []
    for n in nbhds:
        cnt = int(counts.get(n.id, 0))
        dens = round(cnt / max(n.area_sq_km, 0.1), 2)
        nearest = round(min((utm_distance_km(n.centroid_lat, n.centroid_lon, la, lo) for la, lo in comp_pts[:1500]), default=0.0), 2) if comp_pts else None
        intensity = "Very High" if dens >= 20 else "High" if dens >= 10 else "Moderate" if dens >= 4 else "Low / Underserved"
        items.append({
            "neighbourhood_id": n.id, "name": n.name, "zone": n.zone, "area_sq_km": round(n.area_sq_km, 2),
            "competitor_count": cnt, "density_per_sq_km": dens, "nearest_competitor_km": nearest, "intensity": intensity,
        })
    items.sort(key=lambda x: x["density_per_sq_km"], reverse=True)
    return {"category": category or "all_retail", "items": items}


@router.patch("/competition/{competitor_id}/verify")
def verify_competitor(
    competitor_id: int,
    status_val: str = Query(default="verified", alias="status"),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("Administrator", "Analyst")),
):
    comp = db.query(CompetitorLocation).filter_by(id=competitor_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Competitor POI not found.")
    if status_val not in ("verified", "unverified_osm", "closed_reported"):
        raise HTTPException(status_code=400, detail="Invalid verification status.")
    comp.verification_status = status_val
    comp.is_active_assumed = status_val != "closed_reported"
    db.commit()
    return {"id": comp.id, "name": comp.name, "verification_status": comp.verification_status}


# ---------------------------------------------------------------------------
# DEMAND ANALYSIS
# ---------------------------------------------------------------------------
@router.get("/demand")
def get_demand_overview(zone: Optional[str] = Query(default=None), db: Session = Depends(get_db)):
    nq = db.query(Neighbourhood)
    if zone and zone != "All":
        nq = nq.filter(Neighbourhood.zone == zone)
    nbhds = nq.all()
    ids = [n.id for n in nbhds]
    n_map = {n.id: n for n in nbhds}
    dems = db.query(DemandIndicator).filter(DemandIndicator.neighbourhood_id.in_(ids), DemandIndicator.category_slug == "all_retail").order_by(DemandIndicator.estimated_demand_score.desc()).all()
    incs = {i.neighbourhood_id: i for i in db.query(IncomeIndicator).filter(IncomeIndicator.neighbourhood_id.in_(ids)).all()}

    measured_cnt = sum(1 for d in dems if d.is_measured_demand)
    avg_est = round(sum(d.estimated_demand_score for d in dems) / max(len(dems), 1), 1)
    avg_gap = round(sum(d.demand_gap_score for d in dems) / max(len(dems), 1), 1)

    return {
        "location_label": LOCATION_LABEL,
        "summary": {
            "areas_analysed": len(dems),
            "measured_demand_areas": measured_cnt,
            "estimated_only_areas": len(dems) - measured_cnt,
            "avg_estimated_demand": avg_est,
            "avg_demand_gap": avg_gap,
        },
        "disclosure": (
            "IMPORTANT: Population density alone does NOT prove purchasing demand. "
            "Measured demand is only populated when anonymized customer/transaction CSV data is uploaded via Dataset Management. "
            "All bundled demand values are clearly labelled Estimated Demand Proxy Indices (0–100)."
        ),
        "top_areas": [
            {
                "neighbourhood_id": d.neighbourhood_id,
                "name": n_map[d.neighbourhood_id].name,
                "zone": n_map[d.neighbourhood_id].zone,
                "is_measured_demand": d.is_measured_demand,
                "estimated_demand_score": d.estimated_demand_score,
                "measured_demand_score": d.measured_demand_score,
                "demand_gap_score": d.demand_gap_score,
                "population_factor": d.population_factor,
                "purchasing_proxy_factor": d.purchasing_proxy_factor,
                "commercial_activity_factor": d.commercial_activity_factor,
                "accessibility_factor": d.accessibility_factor,
                "affluence_tier": incs[d.neighbourhood_id].estimated_affluence_tier if d.neighbourhood_id in incs else "Moderate Proxy",
                "classification": d.data_classification,
            }
            for d in dems
        ],
    }


@router.get("/demand/areas")
def get_demand_areas(zone: Optional[str] = Query(default=None), db: Session = Depends(get_db)):
    return get_demand_overview(zone=zone, db=db)["top_areas"]


# ---------------------------------------------------------------------------
# ML MODEL REGISTRY
# ---------------------------------------------------------------------------
@router.get("/ml/models")
def list_ml_models(db: Session = Depends(get_db)):
    models = db.query(ModelRegistry).order_by(ModelRegistry.id).all()
    return {
        "models": [
            {
                "id": m.id, "model_name": m.model_name, "model_type": m.model_type,
                "version": m.version, "status": m.status, "purpose": m.purpose,
                "hyperparameters": m.hyperparameters, "feature_columns": m.feature_columns,
                "training_rows": m.training_rows, "notes": m.notes,
                "trained_at": m.trained_at.isoformat() if m.trained_at else None,
                "metrics": [
                    {"name": mt.metric_name, "value": mt.metric_value, "unit": mt.metric_unit, "notes": mt.evaluation_notes}
                    for mt in m.metrics
                ],
            }
            for m in models
        ]
    }


@router.post("/ml/retrain-clustering")
def retrain_clustering(
    k_clusters: int = Query(default=5, ge=3, le=8),
    eps_meters: float = Query(default=600.0, ge=200.0, le=2000.0),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("Administrator", "Analyst")),
):
    km = train_kmeans_segmentation(db, n_clusters=k_clusters)
    dbsc = run_and_persist_dbscan_competitors(db, eps_meters=eps_meters, min_samples=5)
    return {"kmeans": km, "dbscan": dbsc}
