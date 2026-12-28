"""SiteSphere Geospatial Analytics Engine.

Uses GeoPandas, Shapely, PyProj (WGS84 <-> UTM Zone 43N / EPSG:32643),
H3 hexagonal indexing, SciPy Gaussian KDE, and scikit-learn DBSCAN.
Never confuses straight-line metric distance with road-network travel distance.
"""
from typing import Any, Dict, List, Optional, Tuple
import json
import math
import numpy as np
import geopandas as gpd
from pyproj import Transformer
from shapely.geometry import Point, Polygon, MultiPolygon, shape, mapping
from shapely.ops import transform
from shapely.validation import make_valid
from scipy.stats import gaussian_kde
from sklearn.cluster import DBSCAN
import h3

from app.core.bengaluru import CRS_WGS84, CRS_UTM43N, BENGALURU_BBOX, is_within_bengaluru

# Reusable transformers (always_xy=True ensures (lon, lat) ordering)
_TO_UTM = Transformer.from_crs(CRS_WGS84, CRS_UTM43N, always_xy=True)
_TO_WGS = Transformer.from_crs(CRS_UTM43N, CRS_WGS84, always_xy=True)


def wgs_to_utm(lon: float, lat: float) -> Tuple[float, float]:
    """Project WGS84 (lon, lat) to EPSG:32643 metres (x, y)."""
    return _TO_UTM.transform(lon, lat)


def utm_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Straight-line metric distance in kilometres using EPSG:32643 projection."""
    x1, y1 = _TO_UTM.transform(lon1, lat1)
    x2, y2 = _TO_UTM.transform(lon2, lat2)
    return math.hypot(x2 - x1, y2 - y1) / 1000.0


def batch_utm_xy(lats: np.ndarray, lons: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """Vectorized projection of WGS84 arrays to EPSG:32643 metres."""
    xs, ys = _TO_UTM.transform(lons, lats)
    return np.asarray(xs, dtype=float), np.asarray(ys, dtype=float)


def geometry_area_sq_km(geojson_geom: Dict[str, Any]) -> float:
    """Compute true planar area in sq km in EPSG:32643 (UTM 43N)."""
    geom = shape(geojson_geom)
    if not geom.is_valid:
        geom = make_valid(geom)
    proj_geom = transform(_TO_UTM.transform, geom)
    return max(float(proj_geom.area) / 1_000_000.0, 0.0001)


def geometry_centroid_wgs84(geojson_geom: Dict[str, Any]) -> Tuple[float, float]:
    """Compute representative point / centroid (lat, lon) in WGS84."""
    geom = shape(geojson_geom)
    if not geom.is_valid:
        geom = make_valid(geom)
    pt = geom.representative_point() if not geom.contains(geom.centroid) else geom.centroid
    return float(pt.y), float(pt.x)


def validate_and_fix_geometry(geom_obj: Any) -> Tuple[Optional[Any], bool, str]:
    """Validate geometry; repair minor self-intersections with make_valid."""
    if geom_obj is None or geom_obj.is_empty:
        return None, False, "Empty geometry"
    if geom_obj.is_valid:
        return geom_obj, True, "valid"
    repaired = make_valid(geom_obj)
    if repaired is None or repaired.is_empty:
        return None, False, "Unrecoverable invalid geometry"
    return repaired, True, "repaired"


def to_multipolygon(geom_obj: Any) -> Optional[MultiPolygon]:
    if isinstance(geom_obj, Polygon):
        return MultiPolygon([geom_obj])
    if isinstance(geom_obj, MultiPolygon):
        return geom_obj
    if hasattr(geom_obj, "geoms"):
        polys = [g for g in geom_obj.geoms if isinstance(g, Polygon)]
        if polys:
            return MultiPolygon(polys)
    return None


def points_within_buffer_km(
    center_lat: float,
    center_lon: float,
    points_lat_lon: np.ndarray,
    radius_km: float,
) -> np.ndarray:
    """Return boolean mask of points within straight-line UTM 43N buffer radius_km."""
    if points_lat_lon.size == 0:
        return np.array([], dtype=bool)
    cx, cy = wgs_to_utm(center_lon, center_lat)
    xs, ys = batch_utm_xy(points_lat_lon[:, 0], points_lat_lon[:, 1])
    dists_m = np.hypot(xs - cx, ys - cy)
    return dists_m <= (radius_km * 1000.0)


def create_buffer_polygon_geojson(lat: float, lon: float, radius_km: float, resolution: int = 32) -> Dict[str, Any]:
    """Generate a true metric buffer circle GeoJSON polygon around (lat, lon) via EPSG:32643."""
    cx, cy = wgs_to_utm(lon, lat)
    circle_utm = Point(cx, cy).buffer(radius_km * 1000.0, resolution=resolution)
    circle_wgs = transform(_TO_WGS.transform, circle_utm)
    return mapping(circle_wgs)


def run_dbscan_competitors(
    coords_lat_lon: List[Tuple[float, float]],
    eps_meters: float = 600.0,
    min_samples: int = 5,
) -> Tuple[np.ndarray, Dict[str, Any]]:
    """Cluster competitor points in EPSG:32643 metric coordinates via DBSCAN.

    Returns array of cluster labels (-1 = noise/isolated) and summary metrics.
    """
    n = len(coords_lat_lon)
    if n == 0:
        return np.array([], dtype=int), {
            "total_points": 0,
            "num_clusters": 0,
            "noise_points": 0,
            "clustered_pct": 0.0,
            "eps_meters": eps_meters,
            "min_samples": min_samples,
            "crs": CRS_UTM43N,
        }
    arr = np.asarray(coords_lat_lon, dtype=float)
    xs, ys = batch_utm_xy(arr[:, 0], arr[:, 1])
    xy = np.column_stack([xs, ys])
    labels = DBSCAN(eps=eps_meters, min_samples=min_samples, metric="euclidean").fit_predict(xy)
    unique_clusters = [c for c in set(labels.tolist()) if c != -1]
    noise_count = int(np.sum(labels == -1))
    clustered_pct = round(((n - noise_count) / max(n, 1)) * 100.0, 2)
    return labels, {
        "total_points": n,
        "num_clusters": len(unique_clusters),
        "noise_points": noise_count,
        "clustered_pct": clustered_pct,
        "eps_meters": eps_meters,
        "min_samples": min_samples,
        "crs": CRS_UTM43N,
    }


def compute_kde_heatmap_points(
    coords_lat_lon: List[Tuple[float, float]],
    weights: Optional[List[float]] = None,
    grid_size: int = 42,
) -> List[List[float]]:
    """Compute Gaussian Kernel Density Estimation over Bengaluru coordinates.

    Returns [[lat, lon, normalized_intensity], ...] filtered to Bengaluru bbox.
    """
    if len(coords_lat_lon) < 5:
        return [[lat, lon, 0.5] for lat, lon in coords_lat_lon]
    arr = np.asarray(coords_lat_lon, dtype=float)
    lats = arr[:, 0]
    lons = arr[:, 1]
    # Use bounded sample if extremely large for fast API responsiveness
    if len(lats) > 2500:
        idx = np.linspace(0, len(lats) - 1, 2500, dtype=int)
        lats = lats[idx]
        lons = lons[idx]
        if weights is not None:
            weights = np.asarray(weights, dtype=float)[idx]
    try:
        # Guard against singular covariance
        if np.std(lats) < 1e-5 or np.std(lons) < 1e-5:
            return [[float(la), float(lo), 0.7] for la, lo in zip(lats[:200], lons[:200])]
        values = np.vstack([lons, lats])
        kde = gaussian_kde(values, weights=weights, bw_method="scott")
        lon_grid = np.linspace(max(lons.min() - 0.01, BENGALURU_BBOX["min_lon"]), min(lons.max() + 0.01, BENGALURU_BBOX["max_lon"]), grid_size)
        lat_grid = np.linspace(max(lats.min() - 0.01, BENGALURU_BBOX["min_lat"]), min(lats.max() + 0.01, BENGALURU_BBOX["max_lat"]), grid_size)
        llon, llat = np.meshgrid(lon_grid, lat_grid)
        positions = np.vstack([llon.ravel(), llat.ravel()])
        z = kde(positions)
        z_max = float(z.max()) if z.size else 1.0
        if z_max <= 0:
            return []
        z_norm = z / z_max
        out = []
        for la, lo, val in zip(llat.ravel(), llon.ravel(), z_norm):
            if val >= 0.08 and is_within_bengaluru(float(la), float(lo)):
                out.append([round(float(la), 5), round(float(lo), 5), round(float(val), 4)])
        return out
    except Exception:
        return [[round(float(la), 5), round(float(lo), 5), 0.5] for la, lo in coords_lat_lon[:400]]


def generate_bengaluru_h3_grid(boundary_union_geojson: Dict[str, Any], resolution: int = 7) -> List[Dict[str, Any]]:
    """Cover Bengaluru union boundary with H3 hexagonal cells (resolution 7 ~ 5.16 km² or 8 ~ 0.74 km²)."""
    union_geom = shape(boundary_union_geojson)
    if not union_geom.is_valid:
        union_geom = make_valid(union_geom)
    # Build H3 cells from polygon using h3 v4 API
    polys = [union_geom] if isinstance(union_geom, Polygon) else list(union_geom.geoms)
    hex_ids = set()
    for poly in polys:
        if not isinstance(poly, Polygon):
            continue
        outer = [(lat, lon) for lon, lat in poly.exterior.coords]
        h3_poly = h3.LatLngPoly(outer)
        try:
            cells = h3.polygon_to_cells(h3_poly, resolution)
            hex_ids.update(cells)
        except Exception:
            continue
    # Fallback bounding grid if polygon fill returned empty due to ring orientation
    if not hex_ids:
        lats = np.linspace(12.835, 13.140, 26)
        lons = np.linspace(77.465, 77.780, 26)
        for la in lats:
            for lo in lons:
                if union_geom.contains(Point(lo, la)):
                    hex_ids.add(h3.latlng_to_cell(float(la), float(lo), resolution))
    results = []
    for hid in sorted(hex_ids):
        c_lat, c_lon = h3.cell_to_latlng(hid)
        boundary_latlng = h3.cell_to_boundary(hid)
        ring = [[lon, lat] for lat, lon in boundary_latlng]
        ring.append(ring[0])
        geom = {"type": "Polygon", "coordinates": [ring]}
        area_km2 = float(h3.cell_area(hid, unit="km^2"))
        results.append({
            "h3_index": hid,
            "resolution": resolution,
            "center_lat": round(float(c_lat), 6),
            "center_lon": round(float(c_lon), 6),
            "area_sq_km": round(area_km2, 4),
            "geometry_geojson": json.dumps(geom),
        })
    return results


def point_in_ward_join(
    points_df_lat_lon: List[Tuple[float, float]],
    wards_records: List[Tuple[int, str, str]],
) -> List[Optional[int]]:
    """Spatial point-in-polygon join mapping (lat, lon) -> neighbourhood_id via GeoPandas sjoin.

    wards_records: list of (neighbourhood_id, zone, geometry_geojson_str)
    """
    if not points_df_lat_lon or not wards_records:
        return [None] * len(points_df_lat_lon)
    ward_geoms = []
    ward_ids = []
    for nid, _zone, gj in wards_records:
        if not gj:
            continue
        g = shape(json.loads(gj))
        if not g.is_valid:
            g = make_valid(g)
        ward_geoms.append(g)
        ward_ids.append(nid)
    wards_gdf = gpd.GeoDataFrame({"neighbourhood_id": ward_ids}, geometry=ward_geoms, crs=CRS_WGS84)
    pts_geom = [Point(lon, lat) for lat, lon in points_df_lat_lon]
    pts_gdf = gpd.GeoDataFrame({"idx": np.arange(len(pts_geom))}, geometry=pts_geom, crs=CRS_WGS84)
    joined = gpd.sjoin(pts_gdf, wards_gdf, how="left", predicate="intersects")
    # Deduplicate points on shared ward borders by keeping first match
    joined = joined.drop_duplicates(subset=["idx"]).sort_values("idx")
    out: List[Optional[int]] = []
    for val in joined["neighbourhood_id"].tolist():
        if val is None or (isinstance(val, float) and math.isnan(val)):
            out.append(None)
        else:
            out.append(int(val))
    return out
