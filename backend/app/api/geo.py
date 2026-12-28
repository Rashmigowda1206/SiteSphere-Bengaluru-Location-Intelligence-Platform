"""Bengaluru Geographical, Boundary, Search & Map Layer endpoints."""
from typing import Any, Dict, List, Optional
import json
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.bengaluru import (
    BENGALURU_BBOX,
    CRS_UTM43N,
    CRS_WGS84,
    DEFAULT_CENTER_LAT,
    DEFAULT_CENTER_LON,
    DEFAULT_ZOOM,
    FEATURED_LOCALITIES,
    LOCATION_LABEL,
    ZONE_NAMES,
    is_within_bengaluru,
)
from app.database.session import get_db
from app.geospatial.spatial_ops import (
    compute_kde_heatmap_points,
    create_buffer_polygon_geojson,
    utm_distance_km,
)
from app.models import (
    AccessibilityMetric,
    AdministrativeBoundary,
    BusinessLocation,
    CandidateSite,
    CompetitorLocation,
    DemandIndicator,
    DemographicRecord,
    GeographicGrid,
    IncomeIndicator,
    LocationRecommendation,
    Neighbourhood,
    PopulationRecord,
    StoreLocation,
    SuitabilityScore,
)

router = APIRouter(prefix="/geo", tags=["Geography & Bengaluru Map"])


@router.get("/bengaluru")
def get_bengaluru_metadata(db: Session = Depends(get_db)):
    study_area = db.query(AdministrativeBoundary).filter_by(boundary_type="STUDY_AREA").first()
    b198_cnt = db.query(AdministrativeBoundary).filter_by(boundary_type="BBMP_WARD_198_2012").count()
    b243_cnt = db.query(AdministrativeBoundary).filter_by(boundary_type="BBMP_WARD_243_2022").count()
    metro_lines = db.query(AdministrativeBoundary).filter_by(boundary_type="NAMMA_METRO_LINE").all()
    return {
        "city": "Bengaluru",
        "state": "Karnataka",
        "country": "India",
        "location_label": LOCATION_LABEL,
        "center": {"lat": DEFAULT_CENTER_LAT, "lon": DEFAULT_CENTER_LON},
        "default_zoom": DEFAULT_ZOOM,
        "bbox": BENGALURU_BBOX,
        "zones": ZONE_NAMES,
        "crs": {"web_map": CRS_WGS84, "metric_analytics": CRS_UTM43N},
        "boundary_vintages": [
            {"type": "BBMP_WARD_198_2012", "label": "BBMP 198 Wards (2012 — Census 2011 Aligned)", "count": b198_cnt, "primary": True},
            {"type": "BBMP_WARD_243_2022", "label": "BBMP 243 Wards (2022 KGIS Delimitation)", "count": b243_cnt, "primary": False},
        ],
        "study_area_sq_km": study_area.area_sq_km if study_area else 0.0,
        "study_area_geojson": json.loads(study_area.geometry_geojson) if study_area and study_area.geometry_geojson else None,
        "metro_lines": [
            {"name": ml.boundary_name, "properties": ml.properties, "geometry": json.loads(ml.geometry_geojson)}
            for ml in metro_lines if ml.geometry_geojson
        ],
        "supported_layers": [
            {"key": "suitability_score", "label": "Location Suitability Score", "type": "choropleth"},
            {"key": "population_density", "label": "Population Density (Census 2011)", "type": "choropleth"},
            {"key": "income_affluence", "label": "Purchasing Power Proxy", "type": "choropleth"},
            {"key": "demand_potential", "label": "Demand Potential (Estimated)", "type": "choropleth"},
            {"key": "market_saturation", "label": "Market Saturation", "type": "choropleth"},
            {"key": "accessibility", "label": "Transit Accessibility", "type": "choropleth"},
            {"key": "existing_retail", "label": "Existing Retail Stores (OSM)", "type": "points"},
            {"key": "competitors", "label": "Competitor Locations & Clusters", "type": "points"},
            {"key": "shopping_centres", "label": "Shopping Centres & Malls", "type": "points"},
            {"key": "commercial_areas", "label": "Commercial Anchors & Hubs", "type": "points"},
            {"key": "recommended_sites", "label": "Recommended Expansion Sites", "type": "points"},
            {"key": "competitor_heatmap", "label": "Competitor KDE Heatmap", "type": "heatmap"},
            {"key": "h3_grid", "label": "H3 Spatial Grid (Res 7)", "type": "grid"},
            {"key": "bbmp_243_overlay", "label": "BBMP 243-Ward Ref (2022)", "type": "boundary"},
            {"key": "metro_lines", "label": "Namma Metro Network", "type": "lines"},
        ],
    }


@router.get("/neighbourhoods")
def list_neighbourhoods(
    zone: Optional[str] = Query(default=None),
    featured_only: bool = Query(default=False),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=250, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    include_geometry: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    q = db.query(Neighbourhood)
    if zone and zone != "All":
        q = q.filter(Neighbourhood.zone == zone)
    if featured_only:
        q = q.filter(Neighbourhood.is_featured_hub.is_(True))
    if search:
        term = f"%{search.strip().lower()}%"
        q = q.filter(func.lower(Neighbourhood.name).like(term) | func.lower(Neighbourhood.zone).like(term) | func.lower(Neighbourhood.assembly_constituency).like(term))

    total = q.count()
    items = q.order_by(Neighbourhood.name).offset(offset).limit(limit).all()
    ids = [i.id for i in items]

    scores = {s.neighbourhood_id: s for s in db.query(SuitabilityScore).filter(SuitabilityScore.neighbourhood_id.in_(ids), SuitabilityScore.category_slug == "all_retail").all()}
    pops = {p.neighbourhood_id: p for p in db.query(PopulationRecord).filter(PopulationRecord.neighbourhood_id.in_(ids), PopulationRecord.reference_year == 2011).all()}
    incs = {inc.neighbourhood_id: inc for inc in db.query(IncomeIndicator).filter(IncomeIndicator.neighbourhood_id.in_(ids)).all()}
    accs = {a.neighbourhood_id: a for a in db.query(AccessibilityMetric).filter(AccessibilityMetric.neighbourhood_id.in_(ids)).all()}
    dems = {d.neighbourhood_id: d for d in db.query(DemandIndicator).filter(DemandIndicator.neighbourhood_id.in_(ids), DemandIndicator.category_slug == "all_retail").all()}
    biz_cnt = dict(db.query(BusinessLocation.neighbourhood_id, func.count(BusinessLocation.id)).filter(BusinessLocation.neighbourhood_id.in_(ids)).group_by(BusinessLocation.neighbourhood_id).all())
    comp_cnt = dict(db.query(CompetitorLocation.neighbourhood_id, func.count(CompetitorLocation.id)).filter(CompetitorLocation.neighbourhood_id.in_(ids)).group_by(CompetitorLocation.neighbourhood_id).all())

    results = []
    for n in items:
        sc = scores.get(n.id)
        pr = pops.get(n.id)
        inc = incs.get(n.id)
        ac = accs.get(n.id)
        dm = dems.get(n.id)
        rec = {
            "id": n.id,
            "code": n.code,
            "name": n.name,
            "ward_no": n.ward_no,
            "zone": n.zone,
            "assembly_constituency": n.assembly_constituency,
            "boundary_vintage": n.boundary_vintage,
            "is_featured_hub": n.is_featured_hub,
            "localities_aliases": n.localities_aliases or [],
            "centroid_lat": n.centroid_lat,
            "centroid_lon": n.centroid_lon,
            "area_sq_km": n.area_sq_km,
            "population_2011": pr.total_population if pr else None,
            "households_2011": pr.households if pr else None,
            "population_density_2011": pr.population_density_per_sq_km if pr else None,
            "purchasing_power_proxy": inc.purchasing_power_proxy_score if inc else None,
            "accessibility_score": ac.accessibility_score if ac else None,
            "nearest_metro_km": ac.distance_to_nearest_metro_km if ac else None,
            "nearest_metro_station": ac.nearest_metro_station_name if ac else None,
            "bus_stops_1km": ac.bus_stops_within_1km if ac else 0,
            "estimated_demand_score": dm.estimated_demand_score if dm else None,
            "suitability_score": sc.total_score if sc else None,
            "suitability_category": sc.category_label if sc else None,
            "market_segment": sc.market_segment if sc else None,
            "business_count": int(biz_cnt.get(n.id, 0)),
            "competitor_count": int(comp_cnt.get(n.id, 0)),
            "data_quality_score": n.data_quality_score,
            "data_classification": n.data_classification,
        }
        if include_geometry and n.geometry_geojson:
            rec["geometry"] = json.loads(n.geometry_geojson)
        results.append(rec)

    return {"total": total, "limit": limit, "offset": offset, "location_label": LOCATION_LABEL, "items": results}


@router.get("/neighbourhoods/{neighbourhood_id}")
def get_neighbourhood_detail(neighbourhood_id: int, db: Session = Depends(get_db)):
    n = db.query(Neighbourhood).filter(Neighbourhood.id == neighbourhood_id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Bengaluru neighbourhood/ward not found.")
    pop11 = db.query(PopulationRecord).filter_by(neighbourhood_id=n.id, reference_year=2011).first()
    pop01 = db.query(PopulationRecord).filter_by(neighbourhood_id=n.id, reference_year=2001).first()
    demo = db.query(DemographicRecord).filter_by(neighbourhood_id=n.id).order_by(DemographicRecord.reference_year.desc()).first()
    inc = db.query(IncomeIndicator).filter_by(neighbourhood_id=n.id).first()
    acc = db.query(AccessibilityMetric).filter_by(neighbourhood_id=n.id).first()
    dem = db.query(DemandIndicator).filter_by(neighbourhood_id=n.id, category_slug="all_retail").first()
    sc = db.query(SuitabilityScore).filter_by(neighbourhood_id=n.id, category_slug="all_retail").first()
    rec = db.query(LocationRecommendation).filter_by(neighbourhood_id=n.id, category_slug="all_retail").first()
    cand = db.query(CandidateSite).filter_by(neighbourhood_id=n.id).first()

    cat_breakdown = [
        {"category_slug": slug, "count": cnt}
        for slug, cnt in db.query(BusinessLocation.category_slug, func.count(BusinessLocation.id))
        .filter(BusinessLocation.neighbourhood_id == n.id)
        .group_by(BusinessLocation.category_slug)
        .order_by(func.count(BusinessLocation.id).desc())
        .all()
    ]
    sample_competitors = db.query(CompetitorLocation).filter_by(neighbourhood_id=n.id).limit(20).all()

    return {
        "neighbourhood": {
            "id": n.id, "code": n.code, "name": n.name, "ward_no": n.ward_no,
            "zone": n.zone, "assembly_constituency": n.assembly_constituency,
            "boundary_vintage": n.boundary_vintage, "localities_aliases": n.localities_aliases or [],
            "centroid_lat": n.centroid_lat, "centroid_lon": n.centroid_lon,
            "area_sq_km": n.area_sq_km, "data_quality_score": n.data_quality_score,
            "data_quality_notes": n.data_quality_notes, "source_name": n.source_name,
            "geometry": json.loads(n.geometry_geojson) if n.geometry_geojson else None,
        },
        "population": {
            "census_2011": {
                "total": pop11.total_population, "households": pop11.households,
                "avg_household_size": pop11.avg_household_size,
                "density_per_sq_km": pop11.population_density_per_sq_km,
                "vintage_label": pop11.vintage_label, "source": pop11.source_name,
                "classification": pop11.data_classification,
            } if pop11 else None,
            "census_2001": {
                "total": pop01.total_population, "male": pop01.male_population,
                "female": pop01.female_population, "sc": pop01.sc_population, "st": pop01.st_population,
                "density_per_sq_km": pop01.population_density_per_sq_km,
            } if pop01 else None,
            "growth_2001_2011_pct": round(((pop11.total_population - pop01.total_population) / max(pop01.total_population, 1)) * 100.0, 1) if (pop11 and pop01 and pop01.total_population) else None,
        },
        "demographics": {
            "sex_ratio": demo.sex_ratio_f_per_1000_m, "sc_share_pct": demo.sc_share_pct,
            "st_share_pct": demo.st_share_pct, "residential_concentration_index": demo.residential_concentration_index,
            "age_distribution": demo.age_distribution, "household_assets": demo.household_assets,
            "limitations_note": demo.limitations_note,
        } if demo else None,
        "purchasing_power": {
            "proxy_score": inc.purchasing_power_proxy_score, "tier": inc.estimated_affluence_tier,
            "components": inc.proxy_components, "is_proxy": inc.is_proxy,
            "median_household_income_inr": inc.median_household_income_inr,
            "methodology": inc.methodology, "limitations_note": inc.limitations_note,
        } if inc else None,
        "accessibility": {
            "score": acc.accessibility_score, "distance_to_nearest_metro_km": acc.distance_to_nearest_metro_km,
            "nearest_metro_station": acc.nearest_metro_station_name,
            "bus_stops_within_1km": acc.bus_stops_within_1km, "bus_stops_within_2km": acc.bus_stops_within_2km,
            "transit_stops_in_ward": acc.transit_stops_in_ward, "parking_pois_within_1km": acc.parking_pois_within_1km,
            "distance_to_city_center_km": acc.distance_to_city_center_km,
            "distance_type": acc.distance_type, "notes": acc.notes,
        } if acc else None,
        "demand": {
            "estimated_demand_score": dem.estimated_demand_score,
            "measured_demand_score": dem.measured_demand_score,
            "is_measured_demand": dem.is_measured_demand,
            "demand_gap_score": dem.demand_gap_score,
            "methodology": dem.methodology, "limitations_note": dem.limitations_note,
        } if dem else None,
        "suitability": {
            "total_score": sc.total_score, "category_label": sc.category_label,
            "factor_scores": {
                "population": sc.population_score, "purchasing_power": sc.purchasing_power_score,
                "competition_opportunity": sc.competition_opportunity_score, "accessibility": sc.accessibility_score,
                "commercial_activity": sc.commercial_activity_score, "demand": sc.demand_score,
                "network_expansion": sc.network_expansion_score,
            },
            "weights_used": sc.weights_used, "contributions": sc.contributions,
            "strengths": sc.strengths, "weaknesses": sc.weaknesses,
            "data_quality_warnings": sc.data_quality_warnings, "market_segment": sc.market_segment,
        } if sc else None,
        "recommendation": {
            "rank": rec.rank, "opportunity_type": rec.opportunity_type, "headline": rec.headline,
            "rationale": rec.rationale, "cannibalization_risk": rec.cannibalization_risk,
        } if rec else None,
        "candidate_site": {
            "code": cand.code, "name": cand.name, "lat": cand.latitude, "lon": cand.longitude, "origin": cand.site_origin
        } if cand else None,
        "business_categories": cat_breakdown,
        "total_businesses": sum(c["count"] for c in cat_breakdown),
        "total_competitors": db.query(CompetitorLocation).filter_by(neighbourhood_id=n.id).count(),
        "sample_competitors": [
            {"id": c.id, "name": c.name, "category": c.category_slug, "lat": c.latitude, "lon": c.longitude, "verification_status": c.verification_status}
            for c in sample_competitors
        ],
    }


@router.get("/search")
def search_bengaluru_locations(q: str = Query(..., min_length=1, max_length=120), limit: int = Query(default=20, ge=1, le=50), db: Session = Depends(get_db)):
    """Strict Bengaluru-only search across BBMP wards, localities aliases, and featured hubs."""
    term = q.strip().lower()
    results = []
    seen_keys = set()

    # 1. Search featured Bengaluru commercial hubs (MG Road, Indiranagar, Koramangala, Whitefield, etc.)
    nbhds = db.query(Neighbourhood).all()
    for fname, fzone, flat, flon in FEATURED_LOCALITIES:
        if term in fname.lower() or term in fzone.lower():
            # Match parent ward heuristically by nearest centroid (strictly inside Bengaluru)
            parent = min(nbhds, key=lambda n: utm_distance_km(flat, flon, n.centroid_lat, n.centroid_lon)) if nbhds else None
            key = f"hub:{fname.lower()}"
            if key not in seen_keys:
                seen_keys.add(key)
                results.append({
                    "type": "locality_hub",
                    "label": fname,
                    "zone": fzone,
                    "city": "Bengaluru, Karnataka",
                    "lat": flat,
                    "lon": flon,
                    "neighbourhood_id": parent.id if parent else None,
                    "ward_name": parent.name if parent else None,
                })

    # 2. Search BBMP 198 wards & locality aliases
    for n in nbhds:
        alias_match = next((a for a in (n.localities_aliases or []) if term in str(a).lower()), None)
        if term in n.name.lower() or term in (n.assembly_constituency or "").lower() or alias_match:
            key = f"ward:{n.id}"
            if key not in seen_keys:
                seen_keys.add(key)
                results.append({
                    "type": "bbmp_ward",
                    "label": n.name if not alias_match or term in n.name.lower() else f"{alias_match} ({n.name})",
                    "zone": n.zone,
                    "city": "Bengaluru, Karnataka",
                    "ward_no": n.ward_no,
                    "lat": n.centroid_lat,
                    "lon": n.centroid_lon,
                    "neighbourhood_id": n.id,
                    "ward_name": n.name,
                })
        if len(results) >= limit:
            break

    return {
        "query": q,
        "location_scope": LOCATION_LABEL,
        "count": len(results[:limit]),
        "results": results[:limit],
        "note": "Search is strictly restricted to Bengaluru, Karnataka, India.",
    }


@router.get("/layers")
def get_map_layer(
    layer: str = Query(..., description="Layer key from /api/geo/bengaluru"),
    category: Optional[str] = Query(default=None),
    zone: Optional[str] = Query(default=None),
    limit: int = Query(default=1500, ge=10, le=5000),
    db: Session = Depends(get_db),
):
    """Return GeoJSON FeatureCollection or heatmap array for any selectable Bengaluru map layer."""
    choropleth_layers = {
        "suitability_score", "population_density", "income_affluence",
        "demand_potential", "market_saturation", "accessibility",
    }

    if layer in choropleth_layers:
        nq = db.query(Neighbourhood)
        if zone and zone != "All":
            nq = nq.filter(Neighbourhood.zone == zone)
        nbhds = nq.all()
        ids = [n.id for n in nbhds]
        sc_map = {s.neighbourhood_id: s for s in db.query(SuitabilityScore).filter(SuitabilityScore.neighbourhood_id.in_(ids), SuitabilityScore.category_slug == "all_retail").all()}
        pop_map = {p.neighbourhood_id: p for p in db.query(PopulationRecord).filter(PopulationRecord.neighbourhood_id.in_(ids), PopulationRecord.reference_year == 2011).all()}
        inc_map = {i.neighbourhood_id: i for i in db.query(IncomeIndicator).filter(IncomeIndicator.neighbourhood_id.in_(ids)).all()}
        acc_map = {a.neighbourhood_id: a for a in db.query(AccessibilityMetric).filter(AccessibilityMetric.neighbourhood_id.in_(ids)).all()}
        dem_map = {d.neighbourhood_id: d for d in db.query(DemandIndicator).filter(DemandIndicator.neighbourhood_id.in_(ids), DemandIndicator.category_slug == "all_retail").all()}
        comp_cnt = dict(db.query(CompetitorLocation.neighbourhood_id, func.count(CompetitorLocation.id)).filter(CompetitorLocation.neighbourhood_id.in_(ids)).group_by(CompetitorLocation.neighbourhood_id).all())

        features = []
        values = []
        for n in nbhds:
            if not n.geometry_geojson:
                continue
            sc = sc_map.get(n.id)
            pr = pop_map.get(n.id)
            inc = inc_map.get(n.id)
            acc = acc_map.get(n.id)
            dm = dem_map.get(n.id)
            if layer == "suitability_score":
                val = round(sc.total_score, 1) if sc else 0.0
                unit = "/100"
            elif layer == "population_density":
                val = round(pr.population_density_per_sq_km or 0.0, 0) if pr else 0.0
                unit = "people/km² (2011)"
            elif layer == "income_affluence":
                val = round(inc.purchasing_power_proxy_score, 1) if inc else 0.0
                unit = "/100 proxy"
            elif layer == "demand_potential":
                val = round(dm.estimated_demand_score, 1) if dm else 0.0
                unit = "/100 est."
            elif layer == "market_saturation":
                val = round(100.0 - sc.competition_opportunity_score, 1) if sc else 0.0
                unit = "/100 saturation"
            else:  # accessibility
                val = round(acc.accessibility_score, 1) if acc else 0.0
                unit = "/100"
            values.append(val)
            features.append({
                "type": "Feature",
                "geometry": json.loads(n.geometry_geojson),
                "properties": {
                    "id": n.id,
                    "name": n.name,
                    "ward_no": n.ward_no,
                    "zone": n.zone,
                    "value": val,
                    "unit": unit,
                    "area_sq_km": round(n.area_sq_km, 2),
                    "population_2011": pr.total_population if pr else None,
                    "suitability_score": round(sc.total_score, 1) if sc else None,
                    "suitability_category": sc.category_label if sc else None,
                    "competitor_count": int(comp_cnt.get(n.id, 0)),
                    "accessibility_score": round(acc.accessibility_score, 1) if acc else None,
                    "nearest_metro_km": acc.distance_to_nearest_metro_km if acc else None,
                    "purchasing_proxy": round(inc.purchasing_power_proxy_score, 1) if inc else None,
                    "demand_score": round(dm.estimated_demand_score, 1) if dm else None,
                    "centroid_lat": n.centroid_lat,
                    "centroid_lon": n.centroid_lon,
                },
            })
        return {
            "layer": layer,
            "type": "FeatureCollection",
            "meta": {"min": min(values) if values else 0, "max": max(values) if values else 100, "count": len(features)},
            "features": features,
        }

    if layer == "existing_retail":
        q = db.query(BusinessLocation)
        if zone and zone != "All":
            q = q.filter(BusinessLocation.zone == zone)
        if category and category != "all_retail":
            q = q.filter(BusinessLocation.category_slug == category)
        rows = q.limit(limit).all()
        return {
            "layer": layer, "type": "FeatureCollection", "meta": {"count": len(rows)},
            "features": [
                {"type": "Feature", "geometry": {"type": "Point", "coordinates": [r.longitude, r.latitude]},
                 "properties": {"id": r.id, "name": r.name, "category": r.category_slug, "zone": r.zone, "source": r.source_name, "classification": r.data_classification}}
                for r in rows if is_within_bengaluru(r.latitude, r.longitude)
            ],
        }

    if layer == "competitors":
        q = db.query(CompetitorLocation)
        if zone and zone != "All":
            q = q.filter(CompetitorLocation.zone == zone)
        if category and category != "all_retail":
            q = q.filter(CompetitorLocation.category_slug == category)
        rows = q.limit(limit).all()
        return {
            "layer": layer, "type": "FeatureCollection", "meta": {"count": len(rows)},
            "features": [
                {"type": "Feature", "geometry": {"type": "Point", "coordinates": [r.longitude, r.latitude]},
                 "properties": {"id": r.id, "name": r.name, "category": r.category_slug, "zone": r.zone, "cluster_id": r.cluster_id, "verification_status": r.verification_status}}
                for r in rows if is_within_bengaluru(r.latitude, r.longitude)
            ],
        }

    if layer == "shopping_centres":
        rows = db.query(BusinessLocation).filter(BusinessLocation.is_shopping_centre.is_(True)).limit(limit).all()
        return {
            "layer": layer, "type": "FeatureCollection", "meta": {"count": len(rows)},
            "features": [
                {"type": "Feature", "geometry": {"type": "Point", "coordinates": [r.longitude, r.latitude]},
                 "properties": {"id": r.id, "name": r.name, "category": "shopping_centre", "zone": r.zone}}
                for r in rows
            ],
        }

    if layer == "commercial_areas":
        rows = db.query(BusinessLocation).filter(BusinessLocation.is_commercial_anchor.is_(True)).limit(min(limit, 800)).all()
        return {
            "layer": layer, "type": "FeatureCollection", "meta": {"count": len(rows)},
            "features": [
                {"type": "Feature", "geometry": {"type": "Point", "coordinates": [r.longitude, r.latitude]},
                 "properties": {"id": r.id, "name": r.name, "category": r.category_slug, "zone": r.zone}}
                for r in rows
            ],
        }

    if layer == "recommended_sites":
        recs = db.query(LocationRecommendation).filter_by(category_slug="all_retail").order_by(LocationRecommendation.rank).all()
        nbhd_map = {n.id: n for n in db.query(Neighbourhood).all()}
        cand_map = {c.id: c for c in db.query(CandidateSite).all()}
        features = []
        for r in recs:
            n = nbhd_map.get(r.neighbourhood_id)
            if not n or (zone and zone != "All" and n.zone != zone):
                continue
            cand = cand_map.get(r.candidate_site_id) if r.candidate_site_id else None
            lat = cand.latitude if cand else n.centroid_lat
            lon = cand.longitude if cand else n.centroid_lon
            features.append({
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
                "properties": {
                    "id": n.id, "rank": r.rank, "name": n.name, "zone": n.zone,
                    "score": round(r.suitability_score, 1), "opportunity_type": r.opportunity_type,
                    "headline": r.headline, "rationale": r.rationale,
                    "site_name": cand.name if cand else f"{n.name} Ward Centre",
                },
            })
        return {"layer": layer, "type": "FeatureCollection", "meta": {"count": len(features)}, "features": features}

    if layer == "competitor_heatmap":
        q = db.query(CompetitorLocation.latitude, CompetitorLocation.longitude)
        if zone and zone != "All":
            q = q.filter(CompetitorLocation.zone == zone)
        if category and category != "all_retail":
            q = q.filter(CompetitorLocation.category_slug == category)
        pts = [(la, lo) for la, lo in q.all() if is_within_bengaluru(la, lo)]
        heat = compute_kde_heatmap_points(pts, grid_size=38)
        return {"layer": layer, "type": "heatmap", "meta": {"source_points": len(pts), "grid_points": len(heat), "method": "Gaussian KDE (Scott bandwidth)"}, "points": heat}

    if layer == "h3_grid":
        rows = db.query(GeographicGrid).all()
        return {
            "layer": layer, "type": "FeatureCollection", "meta": {"count": len(rows), "resolution": 7},
            "features": [
                {"type": "Feature", "geometry": json.loads(g.geometry_geojson),
                 "properties": {"h3_index": g.h3_index, "zone": g.zone, "value": round(g.suitability_index, 1),
                                "business_count": g.business_count, "competitor_count": g.competitor_count,
                                "demand_index": round(g.demand_index, 1), "area_sq_km": g.area_sq_km}}
                for g in rows
            ],
        }

    if layer == "bbmp_243_overlay":
        rows = db.query(AdministrativeBoundary).filter_by(boundary_type="BBMP_WARD_243_2022").all()
        return {
            "layer": layer, "type": "FeatureCollection", "meta": {"count": len(rows), "vintage": "BBMP 243 Wards (2022 KGIS)"},
            "features": [
                {"type": "Feature", "geometry": json.loads(r.geometry_geojson),
                 "properties": {"code": r.boundary_code, "name": r.boundary_name, "area_sq_km": r.area_sq_km, "vintage": r.boundary_vintage}}
                for r in rows
            ],
        }

    if layer == "metro_lines":
        rows = db.query(AdministrativeBoundary).filter_by(boundary_type="NAMMA_METRO_LINE").all()
        return {
            "layer": layer, "type": "FeatureCollection", "meta": {"count": len(rows)},
            "features": [
                {"type": "Feature", "geometry": json.loads(r.geometry_geojson),
                 "properties": {"name": r.boundary_name, "color": (r.properties or {}).get("description", "purple")}}
                for r in rows
            ],
        }

    raise HTTPException(status_code=400, detail=f"Unknown Bengaluru map layer: {layer}")


@router.get("/buffer")
def compute_buffer_analysis(
    lat: float = Query(...),
    lon: float = Query(...),
    radius_km: float = Query(default=1.5, ge=0.2, le=8.0),
    category: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    """True metric UTM 43N buffer analysis around any Bengaluru coordinate."""
    if not is_within_bengaluru(lat, lon):
        raise HTTPException(status_code=400, detail="Coordinates must lie inside Bengaluru, Karnataka, India.")
    poly = create_buffer_polygon_geojson(lat, lon, radius_km)
    q_comp = db.query(CompetitorLocation)
    if category and category != "all_retail":
        q_comp = q_comp.filter(CompetitorLocation.category_slug == category)
    comps = [c for c in q_comp.all() if utm_distance_km(lat, lon, c.latitude, c.longitude) <= radius_km]
    biz = [b for b in db.query(BusinessLocation).all() if utm_distance_km(lat, lon, b.latitude, b.longitude) <= radius_km]
    nearest_km = min((utm_distance_km(lat, lon, c.latitude, c.longitude) for c in comps), default=None)
    return {
        "center": {"lat": lat, "lon": lon},
        "radius_km": radius_km,
        "distance_type": "straight_line_utm43n (EPSG:32643)",
        "polygon": poly,
        "competitors_in_radius": len(comps),
        "all_businesses_in_radius": len(biz),
        "nearest_competitor_km": round(nearest_km, 2) if nearest_km is not None else None,
        "sample_competitors": [{"name": c.name, "category": c.category_slug, "lat": c.latitude, "lon": c.longitude} for c in comps[:25]],
    }
