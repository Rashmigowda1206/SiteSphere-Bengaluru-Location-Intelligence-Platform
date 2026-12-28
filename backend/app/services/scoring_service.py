"""Location Suitability Scoring & Expansion Recommendation Engine.

Implements the transparent, configurable weighted scoring model from Prompt Section 11:
  Score = (Pop * 0.20) + (Purchasing * 0.20) + (Competition Opp * 0.15)
        + (Accessibility * 0.15) + (Commercial * 0.10) + (Demand * 0.15)
        + (Network Expansion * 0.05)

All factor inputs are min-max / percentile normalized to [0, 100] from real database records.
"""
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
from sqlalchemy.orm import Session

from app.core.bengaluru import DEFAULT_SCORING_WEIGHTS, classify_suitability
from app.geospatial.spatial_ops import utm_distance_km
from app.models import (
    AccessibilityMetric,
    ApplicationSetting,
    BusinessLocation,
    CandidateSite,
    CompetitorLocation,
    DemandIndicator,
    IncomeIndicator,
    LocationRecommendation,
    Neighbourhood,
    PopulationRecord,
    PurchasingRecord,
    StoreLocation,
    SuitabilityScore,
)


def _normalize_array(values: List[float], clip_percentile: float = 97.0) -> np.ndarray:
    arr = np.asarray(values, dtype=float)
    if arr.size == 0:
        return arr
    hi = float(np.percentile(arr, clip_percentile))
    lo = float(np.min(arr))
    if hi <= lo:
        return np.full_like(arr, 50.0)
    norm = (np.clip(arr, lo, hi) - lo) / (hi - lo) * 100.0
    return np.clip(norm, 0.0, 100.0)


def get_active_weights(db: Session) -> Dict[str, float]:
    row = db.query(ApplicationSetting).filter(ApplicationSetting.key == "scoring_weights").first()
    if row and isinstance(row.value, dict):
        weights = {k: float(row.value.get(k, DEFAULT_SCORING_WEIGHTS[k])) for k in DEFAULT_SCORING_WEIGHTS}
        total = sum(weights.values())
        if total > 0:
            return {k: round(v / total, 4) for k, v in weights.items()}
    return dict(DEFAULT_SCORING_WEIGHTS)


def calculate_and_persist_scores(
    db: Session,
    category_slug: str = "all_retail",
    custom_weights: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """Recalculate demand indicators, suitability scores, and expansion recommendations."""
    raw_weights = custom_weights or get_active_weights(db)
    total_w = sum(max(0.0, float(raw_weights.get(k, 0.0))) for k in DEFAULT_SCORING_WEIGHTS)
    if total_w <= 0:
        weights = dict(DEFAULT_SCORING_WEIGHTS)
    else:
        weights = {k: round(max(0.0, float(raw_weights.get(k, DEFAULT_SCORING_WEIGHTS[k]))) / total_w, 4) for k in DEFAULT_SCORING_WEIGHTS}

    nbhds = db.query(Neighbourhood).order_by(Neighbourhood.id).all()
    if not nbhds:
        return {"scored_count": 0, "weights_used": weights}

    own_stores = db.query(StoreLocation).filter(StoreLocation.status == "active").all()
    has_own_stores = len(own_stores) > 0
    has_sales_data = db.query(PurchasingRecord).filter(PurchasingRecord.total_sales_inr.isnot(None)).count() > 0

    raw_pop_density = []
    raw_purch_proxy = []
    raw_comp_density = []
    raw_acc_score = []
    raw_comm_density = []
    raw_network_km = []
    raw_meta = []

    for n in nbhds:
        pop = (
            db.query(PopulationRecord)
            .filter(PopulationRecord.neighbourhood_id == n.id)
            .order_by(PopulationRecord.reference_year.desc())
            .first()
        )
        inc = db.query(IncomeIndicator).filter(IncomeIndicator.neighbourhood_id == n.id).first()
        acc = db.query(AccessibilityMetric).filter(AccessibilityMetric.neighbourhood_id == n.id).first()

        area = max(n.area_sq_km, 0.1)
        biz_q = db.query(BusinessLocation).filter(BusinessLocation.neighbourhood_id == n.id)
        comp_q = db.query(CompetitorLocation).filter(CompetitorLocation.neighbourhood_id == n.id)
        if category_slug and category_slug != "all_retail":
            comp_cnt = comp_q.filter(CompetitorLocation.category_slug == category_slug).count()
        else:
            comp_cnt = comp_q.count()
        biz_cnt = biz_q.count()
        mall_cnt = biz_q.filter(BusinessLocation.is_shopping_centre.is_(True)).count()
        anchor_cnt = biz_q.filter(BusinessLocation.is_commercial_anchor.is_(True)).count()

        # Blend measured sales if uploaded for this neighbourhood
        sales_rows = (
            db.query(PurchasingRecord)
            .filter(PurchasingRecord.neighbourhood_id == n.id, PurchasingRecord.total_sales_inr.isnot(None))
            .all()
        )
        measured_sales = sum(r.total_sales_inr or 0.0 for r in sales_rows) if sales_rows else None

        if has_own_stores:
            nearest_km = min(utm_distance_km(n.centroid_lat, n.centroid_lon, s.latitude, s.longitude) for s in own_stores)
        else:
            nearest_km = 5.0  # Neutral baseline when no existing brand network is uploaded

        pop_density = float(pop.population_density_per_sq_km if pop and pop.population_density_per_sq_km else 0.0)
        pop_total = int(pop.total_population if pop else 0)
        pop_vintage = pop.vintage_label if pop else "Unavailable"
        purch = float(inc.purchasing_power_proxy_score if inc else 40.0)
        acc_val = float(acc.accessibility_score if acc else 35.0)
        comp_density = comp_cnt / area
        comm_intensity = (biz_cnt + mall_cnt * 8 + anchor_cnt * 2) / area

        raw_pop_density.append(pop_density)
        raw_purch_proxy.append(purch)
        raw_comp_density.append(comp_density)
        raw_acc_score.append(acc_val)
        raw_comm_density.append(comm_intensity)
        raw_network_km.append(min(nearest_km, 8.0))
        raw_meta.append({
            "neighbourhood": n,
            "pop_total": pop_total,
            "pop_density": pop_density,
            "pop_vintage": pop_vintage,
            "biz_cnt": biz_cnt,
            "comp_cnt": comp_cnt,
            "comp_density": comp_density,
            "mall_cnt": mall_cnt,
            "anchor_cnt": anchor_cnt,
            "acc_obj": acc,
            "inc_obj": inc,
            "nearest_store_km": nearest_km if has_own_stores else None,
            "measured_sales": measured_sales,
        })

    n_pop = _normalize_array(raw_pop_density, 97.0)
    n_purch = np.clip(np.asarray(raw_purch_proxy, dtype=float), 0.0, 100.0)
    # Competition opportunity: lower saturation => higher whitespace score,
    # while still keeping slight balance so zero-activity deserts don't dominate purely
    n_comp_sat = _normalize_array(raw_comp_density, 96.0)
    n_comp_opp = np.clip(100.0 - n_comp_sat * 0.85, 10.0, 100.0)
    n_acc = np.clip(np.asarray(raw_acc_score, dtype=float), 0.0, 100.0)
    n_comm = _normalize_array(raw_comm_density, 96.0)
    if has_own_stores:
        n_net = _normalize_array(raw_network_km, 95.0)
    else:
        n_net = np.full(len(nbhds), 65.0)

    # Preserve existing K-Means market segments across weight recalculations
    prev_segments = {
        s.neighbourhood_id: s.market_segment
        for s in db.query(SuitabilityScore.neighbourhood_id, SuitabilityScore.market_segment)
        .filter(SuitabilityScore.category_slug == category_slug, SuitabilityScore.market_segment.isnot(None))
        .all()
    }
    if not prev_segments:
        prev_segments = {
            s.neighbourhood_id: s.market_segment
            for s in db.query(SuitabilityScore.neighbourhood_id, SuitabilityScore.market_segment)
            .filter(SuitabilityScore.market_segment.isnot(None))
            .all()
        }

    # Clear existing records for this category
    db.query(SuitabilityScore).filter(SuitabilityScore.category_slug == category_slug).delete()
    db.query(DemandIndicator).filter(DemandIndicator.category_slug == category_slug).delete()
    db.query(LocationRecommendation).filter(LocationRecommendation.category_slug == category_slug).delete()

    scored_items: List[Dict[str, Any]] = []
    for i, meta in enumerate(raw_meta):
        n: Neighbourhood = meta["neighbourhood"]
        pop_s = round(float(n_pop[i]), 2)
        purch_s = round(float(n_purch[i]), 2)
        comp_opp_s = round(float(n_comp_opp[i]), 2)
        acc_s = round(float(n_acc[i]), 2)
        comm_s = round(float(n_comm[i]), 2)
        net_s = round(float(n_net[i]), 2)

        # Demand indicator (estimated unless measured sales exist)
        est_demand = round(float(
            0.35 * pop_s + 0.30 * purch_s + 0.20 * comm_s + 0.15 * acc_s
        ), 2)
        demand_gap = round(float(np.clip(est_demand - (100.0 - comp_opp_s) * 0.55, 0.0, 100.0)), 2)
        is_measured = meta["measured_sales"] is not None
        measured_score = None
        if is_measured:
            measured_score = round(min(100.0, float(np.log1p(meta["measured_sales"]) / 16.0 * 100.0)), 2)
            demand_s = round(0.55 * measured_score + 0.45 * est_demand, 2)
        else:
            demand_s = est_demand

        dem_row = DemandIndicator(
            neighbourhood_id=n.id,
            category_slug=category_slug,
            is_measured_demand=is_measured,
            estimated_demand_score=est_demand,
            measured_demand_score=measured_score,
            population_factor=pop_s,
            purchasing_proxy_factor=purch_s,
            commercial_activity_factor=comm_s,
            accessibility_factor=acc_s,
            demand_gap_score=demand_gap,
            methodology=(
                "Composite Estimated Demand Index = 0.35×Population Density Score + 0.30×Purchasing Proxy Index "
                "+ 0.20×Commercial Activity Score + 0.15×Transit Accessibility Score."
                + (" Blended 45/55 with uploaded transaction sales." if is_measured else "")
            ),
            limitations_note=(
                "Population density alone does not prove purchasing demand. No neighbourhood-level transaction "
                "dataset is bundled by default; upload anonymized sales CSV via Dataset Management for measured demand."
                if not is_measured else "Blended with user-uploaded transaction records."
            ),
            data_classification="USER-UPLOADED DATA" if is_measured else "ESTIMATED DATA",
        )
        db.add(dem_row)

        contributions = {
            "population": round(pop_s * weights["population"], 2),
            "purchasing_power": round(purch_s * weights["purchasing_power"], 2),
            "competition_opportunity": round(comp_opp_s * weights["competition_opportunity"], 2),
            "accessibility": round(acc_s * weights["accessibility"], 2),
            "commercial_activity": round(comm_s * weights["commercial_activity"], 2),
            "demand": round(demand_s * weights["demand"], 2),
            "network_expansion": round(net_s * weights["network_expansion"], 2),
        }
        total = round(float(np.clip(sum(contributions.values()), 0.0, 100.0)), 2)
        cat_label, _color = classify_suitability(total)

        # Explainable strengths, weaknesses, and data quality warnings
        factor_pairs = [
            ("Population Density Potential", pop_s),
            ("Purchasing Power Proxy", purch_s),
            ("Competition Whitespace", comp_opp_s),
            ("Transit Accessibility", acc_s),
            ("Commercial Activity", comm_s),
            ("Estimated Demand Index", demand_s),
        ]
        sorted_f = sorted(factor_pairs, key=lambda x: x[1], reverse=True)
        strengths = [f"Strong {name} ({val:.0f}/100)" for name, val in sorted_f[:3] if val >= 55]
        if not strengths:
            strengths = [f"Relative strength in {sorted_f[0][0]} ({sorted_f[0][1]:.0f}/100)"]
        weaknesses = [f"Lower {name} ({val:.0f}/100)" for name, val in sorted_f[-2:] if val < 55]
        if meta["comp_cnt"] >= 35:
            weaknesses.append(f"High mapped competitor count ({meta['comp_cnt']} POIs) indicates potential saturation")
        if not weaknesses:
            weaknesses = ["No major structural deficits detected across proxy indicators"]

        warnings = [
            f"Population figures reflect historical {meta['pop_vintage']} baseline, not a 2026 census.",
            "Purchasing power uses an open-data urban proxy index (0–100), not verified household income in INR.",
        ]
        if meta["biz_cnt"] < 15:
            warnings.append("Sparse OpenStreetMap business coverage in this ward — verify POIs on-site before lease commitment.")
        if not has_own_stores:
            warnings.append("Network expansion score uses a neutral 65/100 baseline because no own-brand stores are uploaded.")

        score_row = SuitabilityScore(
            neighbourhood_id=n.id,
            category_slug=category_slug,
            total_score=total,
            category_label=cat_label,
            population_score=pop_s,
            purchasing_power_score=purch_s,
            competition_opportunity_score=comp_opp_s,
            accessibility_score=acc_s,
            commercial_activity_score=comm_s,
            demand_score=demand_s,
            network_expansion_score=net_s,
            weights_used=weights,
            contributions=contributions,
            strengths=strengths,
            weaknesses=weaknesses,
            data_quality_warnings=warnings,
            scoring_version="v1.0-weighted",
            market_segment=prev_segments.get(n.id),
            data_classification="ESTIMATED DATA",
        )
        db.add(score_row)
        scored_items.append({
            "neighbourhood": n,
            "score": total,
            "category_label": cat_label,
            "comp_opp": comp_opp_s,
            "demand": demand_s,
            "acc": acc_s,
            "comm": comm_s,
            "pop_s": pop_s,
            "comp_cnt": meta["comp_cnt"],
            "biz_cnt": meta["biz_cnt"],
            "nearest_store_km": meta["nearest_store_km"],
            "strengths": strengths,
            "weaknesses": weaknesses,
            "demand_gap": demand_gap,
        })

    # Rank and generate expansion opportunity recommendations (top 40 Bengaluru wards)
    scored_items.sort(key=lambda x: x["score"], reverse=True)
    for rank_idx, item in enumerate(scored_items[:40], start=1):
        n = item["neighbourhood"]
        if item["demand_gap"] >= 55 and item["comp_opp"] >= 60:
            opp_type = "Underserved High-Demand Growth"
        elif item["comm"] >= 70 and item["acc"] >= 65:
            opp_type = "High-Footfall Commercial Anchor"
        elif item["acc"] >= 75:
            opp_type = "Transit-Oriented Corridor"
        else:
            opp_type = "Balanced Urban Expansion"

        ns_km = item["nearest_store_km"]
        if ns_km is None:
            cannib = "Not Assessed (No Own Stores)"
        elif ns_km < 1.5:
            cannib = f"High Risk ({ns_km:.2f} km to existing store)"
        elif ns_km < 3.0:
            cannib = f"Moderate Risk ({ns_km:.2f} km to existing store)"
        else:
            cannib = f"Low Risk ({ns_km:.2f} km to existing store)"

        headline = f"{n.name} ({n.zone}) — {opp_type}"
        rationale = (
            f"Ranked #{rank_idx} in Bengaluru with a {item['score']:.1f}/100 suitability score "
            f"(Demand {item['demand']:.0f}, Competition Whitespace {item['comp_opp']:.0f}, "
            f"Accessibility {item['acc']:.0f}, Commercial Activity {item['comm']:.0f}). "
            f"Contains {item['biz_cnt']} mapped OSM business POIs and {item['comp_cnt']} mapped competitor outlets "
            f"within {n.area_sq_km:.2f} km²."
        )
        cand = db.query(CandidateSite).filter(CandidateSite.neighbourhood_id == n.id).first()
        db.add(LocationRecommendation(
            neighbourhood_id=n.id,
            candidate_site_id=cand.id if cand else None,
            category_slug=category_slug,
            rank=rank_idx,
            suitability_score=item["score"],
            opportunity_type=opp_type,
            headline=headline,
            rationale=rationale,
            cannibalization_risk=cannib,
            recommended_action="Conduct on-ground footfall audit, verify active competition, and validate commercial lease rates before site selection.",
            data_classification="ESTIMATED DATA",
        ))

    db.commit()
    return {
        "scored_count": len(scored_items),
        "category_slug": category_slug,
        "weights_used": weights,
        "top_location": scored_items[0]["neighbourhood"].name if scored_items else None,
        "top_score": scored_items[0]["score"] if scored_items else 0.0,
    }
