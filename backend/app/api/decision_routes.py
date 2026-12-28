"""Scoring, Expansion Recommendations, Site Comparisons & Own-Store Network endpoints."""
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.bengaluru import LOCATION_LABEL, is_within_bengaluru
from app.core.deps import get_optional_user, record_audit, require_roles
from app.database.session import get_db
from app.models import (
    AccessibilityMetric,
    ApplicationSetting,
    BusinessLocation,
    CandidateSite,
    CompetitorLocation,
    DemandIndicator,
    IncomeIndicator,
    LocationComparison,
    LocationRecommendation,
    Neighbourhood,
    PopulationRecord,
    StoreLocation,
    SuitabilityScore,
    User,
)
from app.services.scoring_service import calculate_and_persist_scores, get_active_weights

router = APIRouter(tags=["Scoring & Expansion"])


class ScoringWeightsRequest(BaseModel):
    category_slug: str = Field(default="all_retail")
    weights: Optional[Dict[str, float]] = None
    persist_default: bool = Field(default=False)


class ComparisonRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    location_ids: List[int] = Field(..., min_length=2, max_length=5)
    category_slug: str = Field(default="all_retail")
    notes: Optional[str] = None


class StoreCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=180)
    store_code: Optional[str] = None
    category_slug: Optional[str] = "supermarket"
    latitude: float
    longitude: float
    monthly_revenue_inr: Optional[float] = None


# ---------------------------------------------------------------------------
# LOCATION SUITABILITY SCORING
# ---------------------------------------------------------------------------
@router.post("/scoring/calculate")
def recalculate_scores(
    payload: ScoringWeightsRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("Administrator", "Analyst")),
):
    if payload.persist_default and payload.weights:
        role_name = user.role.name if user.role else ""
        if role_name != "Administrator":
            raise HTTPException(status_code=403, detail="Only Administrators can update default system scoring weights.")
        setting = db.query(ApplicationSetting).filter_by(key="scoring_weights").first()
        total_w = sum(max(0.0, float(v)) for v in payload.weights.values())
        norm_w = {k: round(max(0.0, float(v)) / max(total_w, 1e-6), 4) for k, v in payload.weights.items()}
        if setting:
            setting.value = norm_w
            setting.updated_by = user.id
        else:
            db.add(ApplicationSetting(key="scoring_weights", value=norm_w, updated_by=user.id))
        db.commit()

    res = calculate_and_persist_scores(db, category_slug=payload.category_slug, custom_weights=payload.weights)
    record_audit(db, "scoring.calculate", user=user, resource_type="suitability_scores", details=res, request=request)
    return res


@router.get("/scoring/rankings")
def get_scoring_rankings(
    zone: Optional[str] = Query(default=None),
    category: str = Query(default="all_retail"),
    classification: Optional[str] = Query(default=None),
    limit: int = Query(default=200, ge=1, le=250),
    db: Session = Depends(get_db),
):
    weights = get_active_weights(db)
    q = db.query(SuitabilityScore, Neighbourhood).join(Neighbourhood, SuitabilityScore.neighbourhood_id == Neighbourhood.id)
    q = q.filter(SuitabilityScore.category_slug == category)
    if zone and zone != "All":
        q = q.filter(Neighbourhood.zone == zone)
    if classification and classification != "All":
        q = q.filter(SuitabilityScore.category_label == classification)
    rows = q.order_by(SuitabilityScore.total_score.desc()).limit(limit).all()

    items = []
    for idx, (s, n) in enumerate(rows, start=1):
        items.append({
            "rank": idx,
            "neighbourhood_id": n.id,
            "name": n.name,
            "ward_no": n.ward_no,
            "zone": n.zone,
            "area_sq_km": round(n.area_sq_km, 2),
            "total_score": s.total_score,
            "category_label": s.category_label,
            "population_score": s.population_score,
            "purchasing_power_score": s.purchasing_power_score,
            "competition_opportunity_score": s.competition_opportunity_score,
            "accessibility_score": s.accessibility_score,
            "commercial_activity_score": s.commercial_activity_score,
            "demand_score": s.demand_score,
            "network_expansion_score": s.network_expansion_score,
            "contributions": s.contributions,
            "market_segment": s.market_segment,
            "strengths": s.strengths,
            "weaknesses": s.weaknesses,
            "data_quality_warnings": s.data_quality_warnings,
            "data_classification": s.data_classification,
        })
    return {"location_label": LOCATION_LABEL, "category_slug": category, "active_weights": weights, "total": len(items), "items": items}


@router.get("/scoring/{location_id}")
def get_location_score_detail(location_id: int, category: str = Query(default="all_retail"), db: Session = Depends(get_db)):
    s = db.query(SuitabilityScore).filter_by(neighbourhood_id=location_id, category_slug=category).first()
    n = db.query(Neighbourhood).filter_by(id=location_id).first()
    if not s or not n:
        raise HTTPException(status_code=404, detail="Scoring record not found for this Bengaluru neighbourhood.")
    return {
        "neighbourhood_id": n.id,
        "name": n.name,
        "zone": n.zone,
        "ward_no": n.ward_no,
        "area_sq_km": round(n.area_sq_km, 2),
        "total_score": s.total_score,
        "category_label": s.category_label,
        "factor_scores": {
            "population": s.population_score,
            "purchasing_power": s.purchasing_power_score,
            "competition_opportunity": s.competition_opportunity_score,
            "accessibility": s.accessibility_score,
            "commercial_activity": s.commercial_activity_score,
            "demand": s.demand_score,
            "network_expansion": s.network_expansion_score,
        },
        "weights_used": s.weights_used,
        "contributions": s.contributions,
        "strengths": s.strengths,
        "weaknesses": s.weaknesses,
        "data_quality_warnings": s.data_quality_warnings,
        "scoring_version": s.scoring_version,
        "market_segment": s.market_segment,
        "data_classification": s.data_classification,
    }


# ---------------------------------------------------------------------------
# EXPANSION OPPORTUNITIES & RECOMMENDATIONS
# ---------------------------------------------------------------------------
@router.get("/expansion/opportunities")
def get_expansion_opportunities(
    zone: Optional[str] = Query(default=None),
    opportunity_type: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(LocationRecommendation, Neighbourhood).join(Neighbourhood, LocationRecommendation.neighbourhood_id == Neighbourhood.id)
    q = q.filter(LocationRecommendation.category_slug == "all_retail")
    if zone and zone != "All":
        q = q.filter(Neighbourhood.zone == zone)
    if opportunity_type and opportunity_type != "All":
        q = q.filter(LocationRecommendation.opportunity_type == opportunity_type)
    rows = q.order_by(LocationRecommendation.rank).all()

    cand_map = {c.id: c for c in db.query(CandidateSite).all()}
    sc_map = {s.neighbourhood_id: s for s in db.query(SuitabilityScore).filter_by(category_slug="all_retail").all()}
    pop_map = {p.neighbourhood_id: p for p in db.query(PopulationRecord).filter_by(reference_year=2011).all()}
    acc_map = {a.neighbourhood_id: a for a in db.query(AccessibilityMetric).all()}
    comp_cnt = dict(db.query(CompetitorLocation.neighbourhood_id, func.count(CompetitorLocation.id)).group_by(CompetitorLocation.neighbourhood_id).all())

    items = []
    for r, n in rows:
        cand = cand_map.get(r.candidate_site_id) if r.candidate_site_id else None
        sc = sc_map.get(n.id)
        pop = pop_map.get(n.id)
        acc = acc_map.get(n.id)
        items.append({
            "id": r.id,
            "rank": r.rank,
            "neighbourhood_id": n.id,
            "name": n.name,
            "zone": n.zone,
            "site_name": cand.name if cand else f"{n.name} Ward Centre",
            "site_origin": cand.site_origin if cand else "ward_centroid",
            "lat": cand.latitude if cand else n.centroid_lat,
            "lon": cand.longitude if cand else n.centroid_lon,
            "suitability_score": r.suitability_score,
            "category_label": sc.category_label if sc else "High Potential",
            "opportunity_type": r.opportunity_type,
            "headline": r.headline,
            "rationale": r.rationale,
            "cannibalization_risk": r.cannibalization_risk,
            "recommended_action": r.recommended_action,
            "population_2011": pop.total_population if pop else None,
            "competitor_count": int(comp_cnt.get(n.id, 0)),
            "nearest_metro_km": acc.distance_to_nearest_metro_km if acc else None,
            "nearest_metro_station": acc.nearest_metro_station_name if acc else None,
            "strengths": sc.strengths if sc else [],
            "data_classification": r.data_classification,
        })

    return {"location_label": LOCATION_LABEL, "total": len(items), "own_stores_count": db.query(StoreLocation).count(), "items": items}


@router.get("/expansion/recommendations")
def get_expansion_recommendations(zone: Optional[str] = Query(default=None), db: Session = Depends(get_db)):
    return get_expansion_opportunities(zone=zone, db=db)


# ---------------------------------------------------------------------------
# SITE COMPARISON (UP TO 5 LOCATIONS)
# ---------------------------------------------------------------------------
def _build_comparison_snapshot(db: Session, location_ids: List[int], category_slug: str = "all_retail") -> tuple:
    sites = []
    for lid in location_ids:
        n = db.query(Neighbourhood).filter_by(id=lid).first()
        if not n:
            continue
        sc = db.query(SuitabilityScore).filter_by(neighbourhood_id=n.id, category_slug=category_slug).first()
        if not sc:
            sc = db.query(SuitabilityScore).filter_by(neighbourhood_id=n.id, category_slug="all_retail").first()
        pop = db.query(PopulationRecord).filter_by(neighbourhood_id=n.id, reference_year=2011).first()
        inc = db.query(IncomeIndicator).filter_by(neighbourhood_id=n.id).first()
        acc = db.query(AccessibilityMetric).filter_by(neighbourhood_id=n.id).first()
        dem = db.query(DemandIndicator).filter_by(neighbourhood_id=n.id, category_slug="all_retail").first()
        biz_c = db.query(BusinessLocation).filter_by(neighbourhood_id=n.id).count()
        comp_c = db.query(CompetitorLocation).filter_by(neighbourhood_id=n.id).count()
        sites.append({
            "neighbourhood_id": n.id,
            "name": n.name,
            "zone": n.zone,
            "area_sq_km": round(n.area_sq_km, 2),
            "lat": n.centroid_lat,
            "lon": n.centroid_lon,
            "population_2011": pop.total_population if pop else None,
            "population_density_2011": round(pop.population_density_per_sq_km, 0) if pop and pop.population_density_per_sq_km else None,
            "households_2011": pop.households if pop else None,
            "purchasing_power_proxy": round(inc.purchasing_power_proxy_score, 1) if inc else 0.0,
            "population_score": round(sc.population_score, 1) if sc else 0.0,
            "competition_opportunity_score": round(sc.competition_opportunity_score, 1) if sc else 0.0,
            "competition_intensity": round(100.0 - sc.competition_opportunity_score, 1) if sc else 0.0,
            "accessibility_score": round(acc.accessibility_score, 1) if acc else 0.0,
            "nearest_metro_km": acc.distance_to_nearest_metro_km if acc else None,
            "bus_stops_1km": acc.bus_stops_within_1km if acc else 0,
            "commercial_activity_score": round(sc.commercial_activity_score, 1) if sc else 0.0,
            "demand_score": round(dem.estimated_demand_score, 1) if dem else 0.0,
            "suitability_score": round(sc.total_score, 1) if sc else 0.0,
            "category_label": sc.category_label if sc else "Unscored",
            "nearby_businesses": biz_c,
            "competitors": comp_c,
            "data_quality_score": n.data_quality_score,
            "market_segment": sc.market_segment if sc else "Unassigned",
        })
    sites.sort(key=lambda s: s["suitability_score"], reverse=True)
    for idx, st in enumerate(sites, start=1):
        st["comparison_rank"] = idx
    winner_id = sites[0]["neighbourhood_id"] if sites else None
    return sites, winner_id


@router.post("/comparison")
def create_comparison(
    payload: ComparisonRequest,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
):
    unique_ids = list(dict.fromkeys(payload.location_ids))
    if len(unique_ids) < 2 or len(unique_ids) > 5:
        raise HTTPException(status_code=400, detail="Select between 2 and 5 unique Bengaluru locations to compare.")
    sites, winner_id = _build_comparison_snapshot(db, unique_ids, payload.category_slug)
    if len(sites) < 2:
        raise HTTPException(status_code=404, detail="Not enough valid Bengaluru neighbourhoods found.")
    comp = LocationComparison(
        title=payload.title.strip(),
        user_id=user.id if user else None,
        category_slug=payload.category_slug,
        location_ids=unique_ids,
        comparison_snapshot=sites,
        winner_neighbourhood_id=winner_id,
        notes=payload.notes,
    )
    db.add(comp)
    db.commit()
    db.refresh(comp)
    return {
        "id": comp.id, "title": comp.title, "category_slug": comp.category_slug,
        "winner_neighbourhood_id": comp.winner_neighbourhood_id,
        "notes": comp.notes, "sites": sites,
        "created_at": comp.created_at.isoformat() if comp.created_at else None,
    }


@router.get("/comparison")
def list_comparisons(db: Session = Depends(get_db)):
    rows = db.query(LocationComparison).order_by(LocationComparison.created_at.desc()).limit(30).all()
    return {
        "items": [
            {
                "id": r.id, "title": r.title, "category_slug": r.category_slug,
                "location_ids": r.location_ids, "sites": r.comparison_snapshot,
                "winner_neighbourhood_id": r.winner_neighbourhood_id, "notes": r.notes,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]
    }


@router.get("/comparison/{comparison_id}")
def get_comparison(comparison_id: int, db: Session = Depends(get_db)):
    r = db.query(LocationComparison).filter_by(id=comparison_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Comparison not found.")
    return {
        "id": r.id, "title": r.title, "category_slug": r.category_slug,
        "location_ids": r.location_ids, "sites": r.comparison_snapshot,
        "winner_neighbourhood_id": r.winner_neighbourhood_id, "notes": r.notes,
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


# ---------------------------------------------------------------------------
# OWN-BRAND EXISTING STORES (for cannibalization checking)
# ---------------------------------------------------------------------------
@router.get("/stores")
def list_own_stores(db: Session = Depends(get_db)):
    rows = db.query(StoreLocation).order_by(StoreLocation.created_at.desc()).all()
    return {
        "count": len(rows),
        "items": [
            {"id": s.id, "store_code": s.store_code, "name": s.name, "category_slug": s.category_slug,
             "latitude": s.latitude, "longitude": s.longitude, "monthly_revenue_inr": s.monthly_revenue_inr,
             "status": s.status, "data_classification": s.data_classification}
            for s in rows
        ],
    }


@router.post("/stores")
def add_own_store(payload: StoreCreateRequest, db: Session = Depends(get_db), user: User = Depends(require_roles("Administrator", "Analyst"))):
    if not is_within_bengaluru(payload.latitude, payload.longitude):
        raise HTTPException(status_code=400, detail="Store coordinates must lie inside Bengaluru, Karnataka, India.")
    s = StoreLocation(
        name=payload.name.strip(),
        store_code=payload.store_code,
        category_slug=payload.category_slug,
        latitude=payload.latitude,
        longitude=payload.longitude,
        monthly_revenue_inr=payload.monthly_revenue_inr,
        source_name="Manual User Entry",
        data_classification="USER-UPLOADED DATA",
    )
    db.add(s)
    db.commit()
    db.refresh(s)
    return {"id": s.id, "name": s.name, "status": "created"}
