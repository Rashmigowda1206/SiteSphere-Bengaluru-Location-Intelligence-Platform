"""Dashboard overview KPIs, chart distributions, and live DB-generated insights."""
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.bengaluru import LOCATION_LABEL, ZONE_NAMES
from app.database.session import get_db
from app.models import (
    AccessibilityMetric,
    AdministrativeBoundary,
    BusinessLocation,
    CompetitorLocation,
    DemandIndicator,
    IncomeIndicator,
    LocationRecommendation,
    Neighbourhood,
    PopulationRecord,
    PurchasingRecord,
    SuitabilityScore,
)

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/overview")
def get_overview(
    zone: Optional[str] = Query(default=None),
    category: str = Query(default="all_retail"),
    db: Session = Depends(get_db),
):
    nq = db.query(Neighbourhood)
    if zone and zone != "All":
        nq = nq.filter(Neighbourhood.zone == zone)
    nbhds = nq.all()
    n_ids = [n.id for n in nbhds]
    n_map = {n.id: n for n in nbhds}

    if not n_ids:
        return {"kpis": {}, "charts": {}, "location_label": LOCATION_LABEL, "empty": True}

    scores = (
        db.query(SuitabilityScore)
        .filter(SuitabilityScore.neighbourhood_id.in_(n_ids), SuitabilityScore.category_slug == category)
        .order_by(SuitabilityScore.total_score.desc())
        .all()
    )
    if not scores and category != "all_retail":
        scores = (
            db.query(SuitabilityScore)
            .filter(SuitabilityScore.neighbourhood_id.in_(n_ids), SuitabilityScore.category_slug == "all_retail")
            .order_by(SuitabilityScore.total_score.desc())
            .all()
        )
    demands = (
        db.query(DemandIndicator)
        .filter(DemandIndicator.neighbourhood_id.in_(n_ids), DemandIndicator.category_slug == "all_retail")
        .all()
    )
    pops = (
        db.query(PopulationRecord)
        .filter(PopulationRecord.neighbourhood_id.in_(n_ids), PopulationRecord.reference_year == 2011)
        .all()
    )
    pop_map = {p.neighbourhood_id: p for p in pops}

    comp_q = db.query(CompetitorLocation).filter(CompetitorLocation.neighbourhood_id.in_(n_ids))
    if category and category != "all_retail":
        comp_q = comp_q.filter(CompetitorLocation.category_slug == category)
    total_competitors = comp_q.count()
    total_businesses = db.query(BusinessLocation).filter(BusinessLocation.neighbourhood_id.in_(n_ids)).count()

    high_potential = sum(1 for s in scores if s.total_score >= 65.0)
    excellent_count = sum(1 for s in scores if s.total_score >= 80.0)
    avg_demand = round(sum(d.estimated_demand_score for d in demands) / max(len(demands), 1), 1)
    # Competition Score = intensity (100 - whitespace)
    avg_comp_intensity = round(sum(100.0 - s.competition_opportunity_score for s in scores) / max(len(scores), 1), 1)
    avg_suitability = round(sum(s.total_score for s in scores) / max(len(scores), 1), 1)
    total_area = round(sum(n.area_sq_km for n in nbhds), 1)
    total_pop_2011 = sum(p.total_population for p in pops)
    total_hh_2011 = sum(p.households or 0 for p in pops)

    top_score_obj = scores[0] if scores else None
    top_nbhd = n_map.get(top_score_obj.neighbourhood_id) if top_score_obj else None
    opp_count = (
        db.query(LocationRecommendation)
        .filter(LocationRecommendation.neighbourhood_id.in_(n_ids), LocationRecommendation.category_slug == "all_retail")
        .count()
    )

    # Chart A: Location Opportunity Distribution
    opp_dist = [
        {"name": "High Opportunity (65+)", "count": sum(1 for s in scores if s.total_score >= 65), "color": "#20A779"},
        {"name": "Medium Opportunity (45–64)", "count": sum(1 for s in scores if 45 <= s.total_score < 65), "color": "#F2A541"},
        {"name": "Low Opportunity (<45)", "count": sum(1 for s in scores if s.total_score < 45), "color": "#E65B6A"},
    ]

    # Chart B: Neighbourhood Comparison (top 12 by suitability)
    comp_by_n = dict(
        db.query(CompetitorLocation.neighbourhood_id, func.count(CompetitorLocation.id))
        .filter(CompetitorLocation.neighbourhood_id.in_(n_ids))
        .group_by(CompetitorLocation.neighbourhood_id)
        .all()
    )
    nbhd_comparison = []
    for s in scores[:12]:
        nb = n_map.get(s.neighbourhood_id)
        if not nb:
            continue
        nbhd_comparison.append({
            "neighbourhood_id": nb.id,
            "name": nb.name[:18],
            "full_name": nb.name,
            "zone": nb.zone,
            "demand": round(s.demand_score, 1),
            "competition_intensity": round(100.0 - s.competition_opportunity_score, 1),
            "suitability": round(s.total_score, 1),
            "competitors": int(comp_by_n.get(nb.id, 0)),
        })

    # Chart C: Population Distribution by Bengaluru Zone (Census 2011 Historical)
    zone_pop: Dict[str, Dict[str, Any]] = {z: {"zone": z.replace(" Bengaluru", ""), "full_zone": z, "population_2011": 0, "households_2011": 0, "wards": 0, "area_sq_km": 0.0, "competitors": 0} for z in ZONE_NAMES}
    for nb in nbhds:
        zp = zone_pop.setdefault(nb.zone, {"zone": nb.zone.replace(" Bengaluru", ""), "full_zone": nb.zone, "population_2011": 0, "households_2011": 0, "wards": 0, "area_sq_km": 0.0, "competitors": 0})
        pr = pop_map.get(nb.id)
        zp["population_2011"] += pr.total_population if pr else 0
        zp["households_2011"] += (pr.households or 0) if pr else 0
        zp["wards"] += 1
        zp["area_sq_km"] = round(zp["area_sq_km"] + nb.area_sq_km, 1)
        zp["competitors"] += int(comp_by_n.get(nb.id, 0))
    zone_distribution = [v for v in zone_pop.values() if v["wards"] > 0]

    # Chart D: Competition Distribution (top 10 wards by mapped competitor count)
    comp_ranking = sorted(
        [{"name": n_map[nid].name[:18], "full_name": n_map[nid].name, "zone": n_map[nid].zone, "competitors": cnt, "density": round(cnt / max(n_map[nid].area_sq_km, 0.1), 1)}
         for nid, cnt in comp_by_n.items() if nid in n_map],
        key=lambda x: x["competitors"],
        reverse=True,
    )[:10]

    # Chart E: Location Suitability Ranking (top 10)
    suitability_ranking = [
        {
            "neighbourhood_id": n_map[s.neighbourhood_id].id,
            "name": n_map[s.neighbourhood_id].name,
            "zone": n_map[s.neighbourhood_id].zone,
            "score": round(s.total_score, 1),
            "category": s.category_label,
            "segment": s.market_segment or "Balanced Urban Mixed-Use",
        }
        for s in scores[:10] if s.neighbourhood_id in n_map
    ]

    # Chart F: Market Demand / Purchasing Trends — honest check for uploaded transaction records
    purchasing_rows = db.query(PurchasingRecord).order_by(PurchasingRecord.period_start).all()
    if purchasing_rows:
        trend_data = [
            {"period": p.period_start, "sales_inr": p.total_sales_inr or 0, "transactions": p.transaction_count or 0, "classification": p.data_classification}
            for p in purchasing_rows[:24]
        ]
        trend_status = "measured"
    else:
        # Show verified historical Census 2001 -> 2011 municipal growth baseline across zones
        pops_2001 = {
            p.neighbourhood_id: p.total_population
            for p in db.query(PopulationRecord).filter(PopulationRecord.neighbourhood_id.in_(n_ids), PopulationRecord.reference_year == 2001).all()
        }
        trend_data = []
        for z in ZONE_NAMES:
            z_nbhds = [n for n in nbhds if n.zone == z]
            if not z_nbhds:
                continue
            p01 = sum(pops_2001.get(n.id, 0) for n in z_nbhds)
            p11 = sum(pop_map[n.id].total_population for n in z_nbhds if n.id in pop_map)
            growth_pct = round(((p11 - p01) / max(p01, 1)) * 100.0, 1) if p01 > 0 else 0.0
            trend_data.append({
                "period": z.replace(" Bengaluru", ""),
                "pop_2001": p01,
                "pop_2011": p11,
                "growth_pct": growth_pct,
                "classification": "OFFICIAL DATA (Historical Census 2001–2011)",
            })
        trend_status = "census_baseline_only"

    return {
        "location_label": LOCATION_LABEL,
        "boundary_vintage": "BBMP 198 Wards (2012) — Census 2011 Aligned",
        "study_area_zone": zone or "All Bengaluru",
        "kpis": {
            "total_analysed_locations": len(nbhds),
            "high_potential_areas": high_potential,
            "excellent_opportunity_areas": excellent_count,
            "existing_competitor_stores": total_competitors,
            "total_mapped_pois": total_businesses,
            "avg_market_demand_score": avg_demand,
            "avg_competition_score": avg_comp_intensity,
            "avg_suitability_score": avg_suitability,
            "top_recommended_location": top_nbhd.name if top_nbhd else "N/A",
            "top_recommended_zone": top_nbhd.zone if top_nbhd else "N/A",
            "top_recommended_score": round(top_score_obj.total_score, 1) if top_score_obj else 0.0,
            "potential_expansion_opportunities": opp_count,
            "analysed_bengaluru_coverage_sq_km": total_area,
            "historical_pop_2011": total_pop_2011,
            "historical_hh_2011": total_hh_2011,
        },
        "charts": {
            "opportunity_distribution": opp_dist,
            "neighbourhood_comparison": nbhd_comparison,
            "population_distribution": zone_distribution,
            "competition_distribution": comp_ranking,
            "suitability_ranking": suitability_ranking,
            "demand_trends": {"status": trend_status, "records": trend_data},
        },
    }


@router.get("/insights")
def get_insights(zone: Optional[str] = Query(default=None), db: Session = Depends(get_db)):
    """Generate analytical insight statements strictly from live database records."""
    nq = db.query(Neighbourhood)
    if zone and zone != "All":
        nq = nq.filter(Neighbourhood.zone == zone)
    nbhds = nq.all()
    n_map = {n.id: n for n in nbhds}
    n_ids = list(n_map.keys())
    if not n_ids:
        return {"insights": []}

    comp_counts = dict(
        db.query(CompetitorLocation.neighbourhood_id, func.count(CompetitorLocation.id))
        .filter(CompetitorLocation.neighbourhood_id.in_(n_ids))
        .group_by(CompetitorLocation.neighbourhood_id)
        .all()
    )
    pop_map = {
        p.neighbourhood_id: p
        for p in db.query(PopulationRecord).filter(PopulationRecord.neighbourhood_id.in_(n_ids), PopulationRecord.reference_year == 2011).all()
    }
    acc_map = {
        a.neighbourhood_id: a
        for a in db.query(AccessibilityMetric).filter(AccessibilityMetric.neighbourhood_id.in_(n_ids)).all()
    }
    scores = (
        db.query(SuitabilityScore)
        .filter(SuitabilityScore.neighbourhood_id.in_(n_ids), SuitabilityScore.category_slug == "all_retail")
        .all()
    )

    insights: List[Dict[str, Any]] = []

    # 1. Underserved dense ward (high density, relatively low mapped competitors)
    underserved = [
        (n_map[s.neighbourhood_id], pop_map.get(s.neighbourhood_id), comp_counts.get(s.neighbourhood_id, 0), s)
        for s in scores
        if pop_map.get(s.neighbourhood_id) and (pop_map[s.neighbourhood_id].population_density_per_sq_km or 0) > 20000
    ]
    if underserved:
        underserved.sort(key=lambda x: (x[1].population_density_per_sq_km / max(x[2] + 1, 1)), reverse=True)
        w, p, c, s = underserved[0]
        insights.append({
            "type": "opportunity",
            "severity": "success",
            "title": f"High Density, Low Mapped Competition in {w.name}",
            "description": (
                f"{w.name} ({w.zone}) recorded {int(p.population_density_per_sq_km):,} residents/km² in historical Census 2011 "
                f"with only {c} mapped OpenStreetMap competitor outlets. Field verification is recommended to confirm true whitespace."
            ),
            "metric": f"{s.total_score:.1f}/100 Suitability",
            "neighbourhood_id": w.id,
        })

    # 2. Saturated commercial core
    saturated = sorted(
        [(n_map[nid], cnt, cnt / max(n_map[nid].area_sq_km, 0.1)) for nid, cnt in comp_counts.items() if nid in n_map],
        key=lambda x: x[2],
        reverse=True,
    )
    if saturated:
        w, c, dens = saturated[0]
        insights.append({
            "type": "competition",
            "severity": "warning",
            "title": f"High Competitor Concentration in {w.name}",
            "description": (
                f"{w.name} ({w.zone}) hosts {c} mapped retail competitor POIs across {w.area_sq_km:.2f} km² "
                f"({dens:.1f} outlets/km²), signalling elevated saturation and strong incumbent presence."
            ),
            "metric": f"{dens:.1f} POIs/km²",
            "neighbourhood_id": w.id,
        })

    # 3. High transit accessibility & demand synergy
    accessible_top = sorted(
        [s for s in scores if s.neighbourhood_id in acc_map and acc_map[s.neighbourhood_id].accessibility_score >= 65],
        key=lambda s: s.total_score,
        reverse=True,
    )
    if accessible_top:
        s = accessible_top[0]
        w = n_map[s.neighbourhood_id]
        a = acc_map[w.id]
        insights.append({
            "type": "accessibility",
            "severity": "info",
            "title": f"Favourable Transit Access & Demand in {w.name}",
            "description": (
                f"{w.name} sits {a.distance_to_nearest_metro_km or 0:.2f} km (straight-line) from {a.nearest_metro_station_name or 'nearest metro'} "
                f"with {a.bus_stops_within_1km} BMTC bus stops within 1 km, supporting a {s.demand_score:.1f}/100 estimated demand score."
            ),
            "metric": f"{a.accessibility_score:.0f}/100 Access",
            "neighbourhood_id": w.id,
        })

    # 4. Data coverage transparency alert
    sparse_cnt = sum(
        1 for n in nbhds
        if db.query(BusinessLocation).filter(BusinessLocation.neighbourhood_id == n.id).count() < 15
    )
    insights.append({
        "type": "data_quality",
        "severity": "neutral",
        "title": "Data Vintage & OSM Coverage Disclosure",
        "description": (
            f"Population reflects historical Census 2011 (198-ward BBMP system). {sparse_cnt} of {len(nbhds)} wards have "
            f"fewer than 15 mapped OpenStreetMap POIs — upload proprietary POS/competitor CSVs for higher local precision."
        ),
        "metric": f"{len(nbhds) - sparse_cnt}/{len(nbhds)} Dense OSM",
        "neighbourhood_id": None,
    })

    return {"insights": insights}
