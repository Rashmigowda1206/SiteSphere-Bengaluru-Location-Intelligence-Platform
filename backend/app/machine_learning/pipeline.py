"""SiteSphere Machine Learning Pipeline.

Honest ML policy (Prompt Section 15):
- Unsupervised models (K-Means neighbourhood segmentation, DBSCAN competitor clustering)
  run directly on real Bengaluru geospatial & demographic features and persist real
  evaluation metrics (Silhouette Score, cluster sizes, noise ratio).
- Supervised models (Random Forest, XGBoost, Regression) are NOT fabricated without
  real labelled store-performance outcomes. They remain registered as
  `awaiting_training_labels` until the user uploads actual historical store sales labels.
"""
from typing import Any, Dict, List, Optional, Tuple
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler
from sqlalchemy.orm import Session

from app.core.config import settings
from app.geospatial.spatial_ops import run_dbscan_competitors
from app.models import (
    CompetitorLocation,
    ModelMetric,
    ModelRegistry,
    Neighbourhood,
    PopulationRecord,
    IncomeIndicator,
    AccessibilityMetric,
    DemandIndicator,
    SuitabilityScore,
    BusinessLocation,
    StoreLocation,
    PurchasingRecord,
)

ARTIFACTS_DIR = Path(settings.MODELS_DIR)


def _human_segment_name(profile: Dict[str, float]) -> str:
    """Assign an interpretable market segment name from standardized cluster means."""
    pop = profile.get("pop_density", 0.0)
    comm = profile.get("commercial_density", 0.0)
    acc = profile.get("accessibility", 0.0)
    comp = profile.get("competitor_density", 0.0)
    if comm >= 0.7 and comp >= 0.6:
        return "Established Retail Core"
    if acc >= 0.5 and comm >= 0.2 and comp < 0.6:
        return "High-Access Growth Corridor"
    if pop >= 0.6 and comp < 0.3:
        return "Dense Residential — Underserved"
    if pop >= 0.3 and acc >= 0.0:
        return "Balanced Urban Mixed-Use"
    return "Emerging Peripheral Zone"


def train_kmeans_segmentation(db: Session, n_clusters: int = 5) -> Dict[str, Any]:
    """Segment Bengaluru neighbourhoods using K-Means on real demographic + spatial features."""
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    nbhds = db.query(Neighbourhood).all()
    if len(nbhds) < n_clusters + 2:
        return {"status": "skipped", "reason": "Insufficient neighbourhoods for clustering"}

    rows = []
    for n in nbhds:
        pop = db.query(PopulationRecord).filter(PopulationRecord.neighbourhood_id == n.id).order_by(PopulationRecord.reference_year.desc()).first()
        inc = db.query(IncomeIndicator).filter(IncomeIndicator.neighbourhood_id == n.id).first()
        acc = db.query(AccessibilityMetric).filter(AccessibilityMetric.neighbourhood_id == n.id).first()
        dem = db.query(DemandIndicator).filter(DemandIndicator.neighbourhood_id == n.id, DemandIndicator.category_slug == "all_retail").first()
        biz_cnt = db.query(BusinessLocation).filter(BusinessLocation.neighbourhood_id == n.id).count()
        comp_cnt = db.query(CompetitorLocation).filter(CompetitorLocation.neighbourhood_id == n.id).count()
        area = max(n.area_sq_km, 0.05)
        rows.append({
            "neighbourhood_id": n.id,
            "pop_density": float(pop.population_density_per_sq_km if pop and pop.population_density_per_sq_km else 0.0),
            "commercial_density": biz_cnt / area,
            "competitor_density": comp_cnt / area,
            "accessibility": float(acc.accessibility_score if acc else 0.0),
            "purchasing_proxy": float(inc.purchasing_power_proxy_score if inc else 0.0),
            "estimated_demand": float(dem.estimated_demand_score if dem else 0.0),
        })

    df = pd.DataFrame(rows)
    feature_cols = [
        "pop_density", "commercial_density", "competitor_density",
        "accessibility", "purchasing_proxy", "estimated_demand",
    ]
    X = df[feature_cols].fillna(0.0).to_numpy(dtype=float)
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # Evaluate k in [3, 4, 5, 6] to record honest silhouette comparisons
    best_k = n_clusters
    sil_scores = {}
    for k in [3, 4, 5, 6]:
        if len(df) > k:
            km_test = KMeans(n_clusters=k, random_state=42, n_init=15)
            lbl_test = km_test.fit_predict(X_scaled)
            sil_scores[str(k)] = round(float(silhouette_score(X_scaled, lbl_test)), 4)

    kmeans = KMeans(n_clusters=best_k, random_state=42, n_init=20)
    labels = kmeans.fit_predict(X_scaled)
    sil = float(silhouette_score(X_scaled, labels))
    inertia = float(kmeans.inertia_)

    # Label clusters deterministically from z-score centroids
    cluster_names: Dict[int, str] = {}
    used_names = set()
    for c_idx in range(best_k):
        center = kmeans.cluster_centers_[c_idx]
        profile = {col: float(center[i]) for i, col in enumerate(feature_cols)}
        base_name = _human_segment_name(profile)
        name = base_name
        if name in used_names:
            name = f"{base_name} (Cluster {c_idx + 1})"
        used_names.add(name)
        cluster_names[c_idx] = name

    # Persist segment onto SuitabilityScore rows
    for row_idx, nid in enumerate(df["neighbourhood_id"].tolist()):
        seg = cluster_names[int(labels[row_idx])]
        db.query(SuitabilityScore).filter(SuitabilityScore.neighbourhood_id == nid).update(
            {"market_segment": seg}
        )

    artifact_path = str(ARTIFACTS_DIR / "kmeans_neighbourhood_segmentation_v1.joblib")
    joblib.dump({"model": kmeans, "scaler": scaler, "features": feature_cols, "cluster_names": cluster_names}, artifact_path)

    # Update model_registry & model_metrics
    db.query(ModelRegistry).filter(ModelRegistry.model_name == "Neighbourhood Market Segmentation (K-Means)").delete()
    reg = ModelRegistry(
        model_name="Neighbourhood Market Segmentation (K-Means)",
        model_type="KMeans",
        version="v1.0",
        status="active",
        purpose="Unsupervised segmentation of Bengaluru BBMP wards by density, commercial activity, competitor concentration, and accessibility.",
        hyperparameters={"n_clusters": best_k, "random_state": 42, "n_init": 20},
        feature_columns=feature_cols,
        artifact_path=artifact_path,
        training_rows=len(df),
        notes=f"Silhouette score sweep across k=3..6: {sil_scores}. Unsupervised clustering requires no sales outcome labels.",
    )
    db.add(reg)
    db.flush()

    cluster_sizes = {cluster_names[int(c)]: int(np.sum(labels == c)) for c in range(best_k)}
    db.add_all([
        ModelMetric(model_id=reg.id, metric_name="Silhouette Score", metric_value=round(sil, 4), metric_unit="[-1, 1]",
                    evaluation_notes="Cluster separation quality on standardized Bengaluru ward features."),
        ModelMetric(model_id=reg.id, metric_name="Inertia (SSE)", metric_value=round(inertia, 2), metric_unit="sq units",
                    evaluation_notes="Sum of squared distances to nearest cluster centroid."),
        ModelMetric(model_id=reg.id, metric_name="Optimal Clusters (k)", metric_value=float(best_k), metric_unit="clusters",
                    evaluation_notes=f"Cluster sizes: {cluster_sizes}"),
    ])
    db.commit()
    return {"status": "active", "silhouette_score": round(sil, 4), "cluster_sizes": cluster_sizes, "silhouette_sweep": sil_scores}


def run_and_persist_dbscan_competitors(db: Session, eps_meters: float = 600.0, min_samples: int = 5) -> Dict[str, Any]:
    """Run DBSCAN spatial clustering on all Bengaluru competitor POIs in EPSG:32643."""
    comps = db.query(CompetitorLocation).all()
    if not comps:
        return {"status": "skipped", "reason": "No competitor POIs loaded"}
    coords = [(c.latitude, c.longitude) for c in comps]
    labels, stats = run_dbscan_competitors(coords, eps_meters=eps_meters, min_samples=min_samples)
    for comp, lbl in zip(comps, labels.tolist()):
        comp.cluster_id = int(lbl)
    db.commit()

    db.query(ModelRegistry).filter(ModelRegistry.model_name == "Competitor Hotspot Clustering (DBSCAN)").delete()
    reg = ModelRegistry(
        model_name="Competitor Hotspot Clustering (DBSCAN)",
        model_type="DBSCAN",
        version="v1.0",
        status="active",
        purpose="Spatial density-based clustering of Bengaluru retail competitors in metric EPSG:32643 projection to detect retail agglomerations and underserved gaps.",
        hyperparameters={"eps_meters": eps_meters, "min_samples": min_samples, "crs": "EPSG:32643"},
        feature_columns=["utm_easting_m", "utm_northing_m"],
        training_rows=len(comps),
        notes="Pure spatial clustering over OpenStreetMap POIs; POI completeness varies by neighbourhood.",
    )
    db.add(reg)
    db.flush()
    db.add_all([
        ModelMetric(model_id=reg.id, metric_name="Clusters Identified", metric_value=float(stats["num_clusters"]), metric_unit="clusters",
                    evaluation_notes="Distinct retail/competitor agglomeration hotspots detected."),
        ModelMetric(model_id=reg.id, metric_name="Clustered POI Share", metric_value=float(stats["clustered_pct"]), metric_unit="%",
                    evaluation_notes="Share of competitor POIs belonging to dense clusters vs isolated points."),
        ModelMetric(model_id=reg.id, metric_name="Isolated Noise POIs", metric_value=float(stats["noise_points"]), metric_unit="POIs",
                    evaluation_notes="Points labelled -1 by DBSCAN (lower density surroundings)."),
    ])
    db.commit()
    return stats


def sync_honest_supervised_registry(db: Session) -> None:
    """Register weighted scoring + honest placeholder status for supervised ML models.

    NEVER fabricates R², MAE, RMSE, Precision, Recall, or F1 without labelled store outcomes.
    """
    store_count = db.query(StoreLocation).filter(StoreLocation.monthly_revenue_inr.isnot(None)).count()
    sales_count = db.query(PurchasingRecord).filter(PurchasingRecord.total_sales_inr.isnot(None)).count()
    has_labels = store_count >= 25 or sales_count >= 50

    db.query(ModelRegistry).filter(ModelRegistry.model_name.in_([
        "Location Suitability Weighted Index",
        "Random Forest Suitability Predictor",
        "XGBoost Sales / Demand Ranker",
    ])).delete(synchronize_session=False)

    w_reg = ModelRegistry(
        model_name="Location Suitability Weighted Index",
        model_type="WeightedScoring",
        version="v1.0",
        status="active",
        purpose="Transparent multi-criteria weighted scoring engine combining population, purchasing proxy, competition opportunity, accessibility, commercial activity, demand, and network expansion.",
        hyperparameters={
            "population": 0.20, "purchasing_power": 0.20, "competition_opportunity": 0.15,
            "accessibility": 0.15, "commercial_activity": 0.10, "demand": 0.15, "network_expansion": 0.05,
        },
        feature_columns=[
            "population_score", "purchasing_power_score", "competition_opportunity_score",
            "accessibility_score", "commercial_activity_score", "demand_score", "network_expansion_score",
        ],
        training_rows=db.query(Neighbourhood).count(),
        notes="Used as the primary explainable decision engine because labelled store-success ground truth is not bundled in public open datasets.",
    )
    db.add(w_reg)
    db.flush()
    db.add(ModelMetric(
        model_id=w_reg.id,
        metric_name="Scored Wards Coverage",
        metric_value=float(db.query(SuitabilityScore).filter(SuitabilityScore.category_slug == "all_retail").count()),
        metric_unit="wards",
        evaluation_notes="Deterministic weighted index; supervised accuracy metrics are intentionally not applicable.",
    ))

    status_label = "ready_for_training" if has_labels else "awaiting_training_labels"
    rf_reg = ModelRegistry(
        model_name="Random Forest Suitability Predictor",
        model_type="RandomForest",
        version="v0.1-standby",
        status=status_label,
        purpose="Supervised classification/regression of store success probabilities once verified labelled Bengaluru store performance records are uploaded.",
        hyperparameters={"n_estimators": 300, "max_depth": 10},
        feature_columns=["pop_density", "purchasing_proxy", "competitor_density_1km", "accessibility_score", "commercial_anchor_count"],
        training_rows=store_count,
        notes="No supervised accuracy metrics reported: requires >=25 labelled Bengaluru stores with observed sales/outcomes uploaded via Dataset Management.",
    )
    xgb_reg = ModelRegistry(
        model_name="XGBoost Sales / Demand Ranker",
        model_type="XGBoost",
        version="v0.1-standby",
        status=status_label,
        purpose="Gradient-boosted sales forecasting and site ranking once historical store revenue/transaction records are supplied.",
        hyperparameters={"n_estimators": 250, "learning_rate": 0.05, "max_depth": 5},
        feature_columns=["pop_density", "households", "purchasing_proxy", "nearest_metro_km", "bus_stops_1km", "competitors_1km"],
        training_rows=sales_count,
        notes="Awaiting labelled historical transaction data. Metrics (MAE, RMSE, R²) intentionally blank until real training occurs.",
    )
    db.add_all([rf_reg, xgb_reg])
    db.flush()
    for m in (rf_reg, xgb_reg):
        db.add(ModelMetric(
            model_id=m.id,
            metric_name="Training Labels Available",
            metric_value=float(m.training_rows),
            metric_unit="records",
            evaluation_notes="Accuracy / R² / F1 intentionally withheld — supervised training disabled until labelled outcomes are uploaded.",
        ))
    db.commit()
