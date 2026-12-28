"""All 27 SiteSphere SQLAlchemy ORM entities.

Supports PostgreSQL + PostGIS natively (see postgres_postgis_schema.sql and Alembic
migrations) and stores WGS84 GeoJSON / WKT geometry strings alongside indexed
latitude/longitude coordinates so the application also runs identically against
SQLite in environments without Docker/PostgreSQL installed.
"""
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# 1. roles & 2. users
# ---------------------------------------------------------------------------
class Role(Base):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), unique=True, nullable=False, index=True)  # Administrator, Analyst, Viewer
    description = Column(Text, nullable=True)
    permissions = Column(JSON, default=dict)
    created_at = Column(DateTime, default=utcnow)

    users = relationship("User", back_populates="role")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    full_name = Column(String(150), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    organization = Column(String(150), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=False)
    last_login_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    role = relationship("Role", back_populates="users")


# ---------------------------------------------------------------------------
# 3. administrative_boundaries & 4. neighbourhoods & 5. geographic_grids
# ---------------------------------------------------------------------------
class AdministrativeBoundary(Base):
    __tablename__ = "administrative_boundaries"

    id = Column(Integer, primary_key=True, index=True)
    boundary_code = Column(String(80), nullable=False, index=True)
    boundary_name = Column(String(150), nullable=False, index=True)
    boundary_type = Column(String(60), nullable=False, index=True)  # BBMP_WARD_198_2012, BBMP_WARD_243_2022, STUDY_AREA
    boundary_vintage = Column(String(40), nullable=False)
    source_name = Column(String(180), nullable=False)
    source_url = Column(String(500), nullable=True)
    crs = Column(String(32), default="EPSG:4326", nullable=False)
    licence = Column(String(120), nullable=True)
    data_classification = Column(String(60), default="OPEN DATA", nullable=False)
    area_sq_km = Column(Float, nullable=True)  # Computed in EPSG:32643
    centroid_lat = Column(Float, nullable=True, index=True)
    centroid_lon = Column(Float, nullable=True, index=True)
    geometry_geojson = Column(Text, nullable=False)
    geometry_wkt = Column(Text, nullable=True)
    properties = Column(JSON, default=dict)
    created_at = Column(DateTime, default=utcnow)

    __table_args__ = (
        UniqueConstraint("boundary_type", "boundary_code", name="uq_boundary_type_code"),
        Index("ix_boundary_type_vintage", "boundary_type", "boundary_vintage"),
    )


class Neighbourhood(Base):
    __tablename__ = "neighbourhoods"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(60), unique=True, nullable=False, index=True)
    name = Column(String(150), nullable=False, index=True)
    ward_no = Column(String(30), nullable=True, index=True)
    boundary_vintage = Column(String(40), nullable=False, default="BBMP 198 Wards (2012)")
    zone = Column(String(60), nullable=False, index=True)  # Central/East/South/North/West Bengaluru
    assembly_constituency = Column(String(120), nullable=True)
    city = Column(String(60), default="Bengaluru", nullable=False)
    state = Column(String(60), default="Karnataka", nullable=False)
    country = Column(String(60), default="India", nullable=False)
    is_featured_hub = Column(Boolean, default=False, index=True)
    localities_aliases = Column(JSON, default=list)
    centroid_lat = Column(Float, nullable=False, index=True)
    centroid_lon = Column(Float, nullable=False, index=True)
    area_sq_km = Column(Float, nullable=False)  # True geodesic/UTM 43N area
    boundary_id = Column(Integer, ForeignKey("administrative_boundaries.id"), nullable=True)
    geometry_geojson = Column(Text, nullable=True)
    data_classification = Column(String(60), default="OPEN DATA", nullable=False)
    data_quality_score = Column(Float, default=80.0)
    data_quality_notes = Column(Text, nullable=True)
    source_name = Column(String(180), default="DataMeet Municipal Spatial Data")
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    boundary = relationship("AdministrativeBoundary")
    population_records = relationship("PopulationRecord", back_populates="neighbourhood")
    demographic_records = relationship("DemographicRecord", back_populates="neighbourhood")
    income_indicators = relationship("IncomeIndicator", back_populates="neighbourhood")
    demand_indicators = relationship("DemandIndicator", back_populates="neighbourhood")
    accessibility_metrics = relationship("AccessibilityMetric", back_populates="neighbourhood")
    suitability_scores = relationship("SuitabilityScore", back_populates="neighbourhood")


class GeographicGrid(Base):
    __tablename__ = "geographic_grids"

    id = Column(Integer, primary_key=True, index=True)
    h3_index = Column(String(32), unique=True, nullable=False, index=True)
    resolution = Column(Integer, nullable=False, default=7)
    center_lat = Column(Float, nullable=False, index=True)
    center_lon = Column(Float, nullable=False, index=True)
    area_sq_km = Column(Float, nullable=False)
    neighbourhood_id = Column(Integer, ForeignKey("neighbourhoods.id"), nullable=True, index=True)
    zone = Column(String(60), nullable=True)
    business_count = Column(Integer, default=0)
    competitor_count = Column(Integer, default=0)
    transit_stop_count = Column(Integer, default=0)
    estimated_pop_density = Column(Float, default=0.0)
    demand_index = Column(Float, default=0.0)
    suitability_index = Column(Float, default=0.0)
    saturation_index = Column(Float, default=0.0)
    geometry_geojson = Column(Text, nullable=False)
    data_classification = Column(String(60), default="ESTIMATED DATA", nullable=False)
    created_at = Column(DateTime, default=utcnow)


# ---------------------------------------------------------------------------
# 6. population_records, 7. demographic_records, 8. income_indicators
# ---------------------------------------------------------------------------
class PopulationRecord(Base):
    __tablename__ = "population_records"

    id = Column(Integer, primary_key=True, index=True)
    neighbourhood_id = Column(Integer, ForeignKey("neighbourhoods.id"), nullable=False, index=True)
    reference_year = Column(Integer, nullable=False, index=True)
    vintage_label = Column(String(80), nullable=False)  # e.g., "Census 2011 (Historical)"
    is_historical = Column(Boolean, default=True, nullable=False)
    is_estimate = Column(Boolean, default=False, nullable=False)
    total_population = Column(Integer, nullable=False)
    male_population = Column(Integer, nullable=True)
    female_population = Column(Integer, nullable=True)
    households = Column(Integer, nullable=True)
    avg_household_size = Column(Float, nullable=True)
    population_density_per_sq_km = Column(Float, nullable=True)
    sc_population = Column(Integer, nullable=True)
    st_population = Column(Integer, nullable=True)
    methodology = Column(Text, nullable=True)
    source_name = Column(String(180), nullable=False)
    data_classification = Column(String(60), nullable=False)  # OFFICIAL DATA / OPEN DATA / ESTIMATED DATA
    created_at = Column(DateTime, default=utcnow)

    neighbourhood = relationship("Neighbourhood", back_populates="population_records")
    __table_args__ = (Index("ix_pop_nbhd_year", "neighbourhood_id", "reference_year"),)


class DemographicRecord(Base):
    __tablename__ = "demographic_records"

    id = Column(Integer, primary_key=True, index=True)
    neighbourhood_id = Column(Integer, ForeignKey("neighbourhoods.id"), nullable=False, index=True)
    reference_year = Column(Integer, nullable=False)
    vintage_label = Column(String(80), nullable=False)
    sex_ratio_f_per_1000_m = Column(Float, nullable=True)
    literacy_rate_pct = Column(Float, nullable=True)
    workforce_participation_pct = Column(Float, nullable=True)
    sc_share_pct = Column(Float, nullable=True)
    st_share_pct = Column(Float, nullable=True)
    residential_concentration_index = Column(Float, nullable=True)
    age_distribution = Column(JSON, default=dict)  # Unavailable unless official/uploaded source exists
    household_assets = Column(JSON, default=dict)  # Unavailable unless Census Houselisting / upload exists
    source_name = Column(String(180), nullable=False)
    data_classification = Column(String(60), nullable=False)
    limitations_note = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    neighbourhood = relationship("Neighbourhood", back_populates="demographic_records")


class IncomeIndicator(Base):
    __tablename__ = "income_indicators"

    id = Column(Integer, primary_key=True, index=True)
    neighbourhood_id = Column(Integer, ForeignKey("neighbourhoods.id"), nullable=False, index=True)
    reference_year = Column(Integer, nullable=False)
    indicator_name = Column(String(120), nullable=False)
    purchasing_power_proxy_score = Column(Float, nullable=False)  # 0-100 proxy index (NOT INR income)
    estimated_affluence_tier = Column(String(50), nullable=False)
    proxy_components = Column(JSON, default=dict)
    is_proxy = Column(Boolean, default=True, nullable=False)
    median_household_income_inr = Column(Float, nullable=True)  # NULL unless user uploads / licensed data
    methodology = Column(Text, nullable=False)
    limitations_note = Column(Text, nullable=False)
    source_name = Column(String(180), nullable=False)
    data_classification = Column(String(60), nullable=False, default="ESTIMATED DATA")
    created_at = Column(DateTime, default=utcnow)

    neighbourhood = relationship("Neighbourhood", back_populates="income_indicators")


# ---------------------------------------------------------------------------
# 9. business_categories, 10. business_locations, 11. competitor_locations
# ---------------------------------------------------------------------------
class BusinessCategory(Base):
    __tablename__ = "business_categories"

    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String(60), unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    group_name = Column(String(60), nullable=False)  # Retail, Food & Beverage, Health, Services, Commercial
    osm_tags = Column(JSON, default=list)
    description = Column(Text, nullable=True)
    icon_name = Column(String(50), default="store")


class BusinessLocation(Base):
    __tablename__ = "business_locations"

    id = Column(Integer, primary_key=True, index=True)
    external_id = Column(String(120), unique=True, nullable=True, index=True)  # e.g., osm:node:12345
    name = Column(String(220), nullable=False, index=True)
    category_slug = Column(String(60), ForeignKey("business_categories.slug"), nullable=False, index=True)
    subcategory = Column(String(80), nullable=True)
    brand = Column(String(120), nullable=True)
    address = Column(String(350), nullable=True)
    neighbourhood_id = Column(Integer, ForeignKey("neighbourhoods.id"), nullable=True, index=True)
    zone = Column(String(60), nullable=True, index=True)
    latitude = Column(Float, nullable=False, index=True)
    longitude = Column(Float, nullable=False, index=True)
    is_complementary = Column(Boolean, default=True)
    is_shopping_centre = Column(Boolean, default=False, index=True)
    is_commercial_anchor = Column(Boolean, default=False, index=True)
    is_verified = Column(Boolean, default=False)
    source_name = Column(String(180), default="OpenStreetMap (Overpass API)")
    osm_last_edited = Column(String(40), nullable=True)
    data_classification = Column(String(60), default="OPEN DATA", nullable=False)
    raw_tags = Column(JSON, default=dict)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    __table_args__ = (Index("ix_biz_lat_lon", "latitude", "longitude"),)


class CompetitorLocation(Base):
    __tablename__ = "competitor_locations"

    id = Column(Integer, primary_key=True, index=True)
    business_location_id = Column(Integer, ForeignKey("business_locations.id"), nullable=True, index=True)
    external_id = Column(String(120), unique=True, nullable=True, index=True)
    name = Column(String(220), nullable=False, index=True)
    category_slug = Column(String(60), ForeignKey("business_categories.slug"), nullable=False, index=True)
    brand = Column(String(120), nullable=True)
    neighbourhood_id = Column(Integer, ForeignKey("neighbourhoods.id"), nullable=True, index=True)
    zone = Column(String(60), nullable=True, index=True)
    latitude = Column(Float, nullable=False, index=True)
    longitude = Column(Float, nullable=False, index=True)
    cluster_id = Column(Integer, nullable=True, index=True)  # DBSCAN cluster label (-1 noise)
    verification_status = Column(String(40), default="unverified_osm", nullable=False)  # unverified_osm, verified, user_uploaded
    is_active_assumed = Column(Boolean, default=True)
    last_verified_at = Column(DateTime, nullable=True)
    source_name = Column(String(180), default="OpenStreetMap (Overpass API)")
    data_classification = Column(String(60), default="OPEN DATA", nullable=False)
    created_at = Column(DateTime, default=utcnow)

    __table_args__ = (Index("ix_comp_lat_lon", "latitude", "longitude"), Index("ix_comp_cat_nbhd", "category_slug", "neighbourhood_id"))


# ---------------------------------------------------------------------------
# 12. store_locations & 13. candidate_sites & 14. purchasing_records
# ---------------------------------------------------------------------------
class StoreLocation(Base):
    """User-owned / uploaded existing retail brand stores (empty unless uploaded/added by user)."""
    __tablename__ = "store_locations"

    id = Column(Integer, primary_key=True, index=True)
    store_code = Column(String(60), unique=True, nullable=True, index=True)
    name = Column(String(180), nullable=False)
    category_slug = Column(String(60), ForeignKey("business_categories.slug"), nullable=True)
    neighbourhood_id = Column(Integer, ForeignKey("neighbourhoods.id"), nullable=True, index=True)
    latitude = Column(Float, nullable=False, index=True)
    longitude = Column(Float, nullable=False, index=True)
    opened_date = Column(String(30), nullable=True)
    monthly_revenue_inr = Column(Float, nullable=True)
    status = Column(String(30), default="active")
    source_name = Column(String(180), default="User Entry")
    data_classification = Column(String(60), default="USER-UPLOADED DATA", nullable=False)
    created_at = Column(DateTime, default=utcnow)


class CandidateSite(Base):
    __tablename__ = "candidate_sites"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(80), unique=True, nullable=False, index=True)
    name = Column(String(200), nullable=False, index=True)
    neighbourhood_id = Column(Integer, ForeignKey("neighbourhoods.id"), nullable=False, index=True)
    zone = Column(String(60), nullable=False, index=True)
    latitude = Column(Float, nullable=False, index=True)
    longitude = Column(Float, nullable=False, index=True)
    site_origin = Column(String(60), nullable=False)  # commercial_poi_node, ward_centroid, user_provided
    target_category_slug = Column(String(60), ForeignKey("business_categories.slug"), nullable=True)
    nearest_existing_store_km = Column(Float, nullable=True)
    nearest_competitor_km = Column(Float, nullable=True)
    competitors_within_1km = Column(Integer, default=0)
    complementary_within_1km = Column(Integer, default=0)
    data_classification = Column(String(60), default="ESTIMATED DATA", nullable=False)
    source_name = Column(String(180), default="Derived from OpenStreetMap + BBMP Spatial Study Area")
    created_at = Column(DateTime, default=utcnow)


class PurchasingRecord(Base):
    """Observed/uploaded transaction or sales records (never invented)."""
    __tablename__ = "purchasing_records"

    id = Column(Integer, primary_key=True, index=True)
    neighbourhood_id = Column(Integer, ForeignKey("neighbourhoods.id"), nullable=True, index=True)
    store_location_id = Column(Integer, ForeignKey("store_locations.id"), nullable=True)
    period_start = Column(String(20), nullable=False, index=True)
    period_end = Column(String(20), nullable=False)
    category_slug = Column(String(60), nullable=True)
    transaction_count = Column(Integer, nullable=True)
    total_sales_inr = Column(Float, nullable=True)
    avg_basket_size_inr = Column(Float, nullable=True)
    source_name = Column(String(180), nullable=False)
    dataset_id = Column(Integer, ForeignKey("datasets.id"), nullable=True)
    data_classification = Column(String(60), default="USER-UPLOADED DATA", nullable=False)
    created_at = Column(DateTime, default=utcnow)


# ---------------------------------------------------------------------------
# 15. demand_indicators, 16. accessibility_metrics, 17. suitability_scores, 18. location_recommendations
# ---------------------------------------------------------------------------
class DemandIndicator(Base):
    __tablename__ = "demand_indicators"

    id = Column(Integer, primary_key=True, index=True)
    neighbourhood_id = Column(Integer, ForeignKey("neighbourhoods.id"), nullable=False, index=True)
    category_slug = Column(String(60), default="all_retail", nullable=False, index=True)
    is_measured_demand = Column(Boolean, default=False, nullable=False)  # True ONLY when backed by uploaded transactions
    estimated_demand_score = Column(Float, nullable=False)  # 0-100
    measured_demand_score = Column(Float, nullable=True)    # NULL when no uploaded sales exist
    population_factor = Column(Float, default=0.0)
    purchasing_proxy_factor = Column(Float, default=0.0)
    commercial_activity_factor = Column(Float, default=0.0)
    accessibility_factor = Column(Float, default=0.0)
    demand_gap_score = Column(Float, default=0.0)
    methodology = Column(Text, nullable=False)
    limitations_note = Column(Text, nullable=False)
    data_classification = Column(String(60), default="ESTIMATED DATA", nullable=False)
    computed_at = Column(DateTime, default=utcnow)

    neighbourhood = relationship("Neighbourhood", back_populates="demand_indicators")


class AccessibilityMetric(Base):
    __tablename__ = "accessibility_metrics"

    id = Column(Integer, primary_key=True, index=True)
    neighbourhood_id = Column(Integer, ForeignKey("neighbourhoods.id"), nullable=False, index=True)
    distance_to_nearest_metro_km = Column(Float, nullable=True)  # Straight-line EPSG:32643 distance (explicitly labelled)
    nearest_metro_station_name = Column(String(150), nullable=True)
    bus_stops_within_1km = Column(Integer, default=0)
    bus_stops_within_2km = Column(Integer, default=0)
    transit_stops_in_ward = Column(Integer, default=0)
    parking_pois_within_1km = Column(Integer, default=0)
    distance_to_city_center_km = Column(Float, nullable=True)
    distance_type = Column(String(40), default="straight_line_utm43n", nullable=False)
    accessibility_score = Column(Float, nullable=False)  # 0-100
    notes = Column(Text, nullable=True)
    computed_at = Column(DateTime, default=utcnow)

    neighbourhood = relationship("Neighbourhood", back_populates="accessibility_metrics")


class SuitabilityScore(Base):
    __tablename__ = "suitability_scores"

    id = Column(Integer, primary_key=True, index=True)
    neighbourhood_id = Column(Integer, ForeignKey("neighbourhoods.id"), nullable=False, index=True)
    candidate_site_id = Column(Integer, ForeignKey("candidate_sites.id"), nullable=True, index=True)
    category_slug = Column(String(60), default="all_retail", nullable=False, index=True)
    total_score = Column(Float, nullable=False, index=True)
    category_label = Column(String(50), nullable=False)  # Excellent Opportunity / High Potential / Moderate / Low
    population_score = Column(Float, nullable=False)
    purchasing_power_score = Column(Float, nullable=False)
    competition_opportunity_score = Column(Float, nullable=False)
    accessibility_score = Column(Float, nullable=False)
    commercial_activity_score = Column(Float, nullable=False)
    demand_score = Column(Float, nullable=False)
    network_expansion_score = Column(Float, nullable=False)
    weights_used = Column(JSON, nullable=False)
    contributions = Column(JSON, nullable=False)
    strengths = Column(JSON, default=list)
    weaknesses = Column(JSON, default=list)
    data_quality_warnings = Column(JSON, default=list)
    scoring_version = Column(String(30), default="v1.0-weighted", nullable=False)
    market_segment = Column(String(80), nullable=True)  # K-Means cluster label
    data_classification = Column(String(60), default="ESTIMATED DATA", nullable=False)
    calculated_at = Column(DateTime, default=utcnow)

    neighbourhood = relationship("Neighbourhood", back_populates="suitability_scores")


class LocationRecommendation(Base):
    __tablename__ = "location_recommendations"

    id = Column(Integer, primary_key=True, index=True)
    neighbourhood_id = Column(Integer, ForeignKey("neighbourhoods.id"), nullable=False, index=True)
    candidate_site_id = Column(Integer, ForeignKey("candidate_sites.id"), nullable=True)
    category_slug = Column(String(60), default="all_retail", nullable=False, index=True)
    rank = Column(Integer, nullable=False, index=True)
    suitability_score = Column(Float, nullable=False)
    opportunity_type = Column(String(80), nullable=False)  # Underserved Growth, Commercial Anchor, Transit Corridor, etc.
    headline = Column(String(220), nullable=False)
    rationale = Column(Text, nullable=False)
    cannibalization_risk = Column(String(40), default="Not Assessed (No Own Stores)", nullable=False)
    recommended_action = Column(Text, nullable=True)
    data_classification = Column(String(60), default="ESTIMATED DATA", nullable=False)
    created_at = Column(DateTime, default=utcnow)


# ---------------------------------------------------------------------------
# 19. location_comparisons
# ---------------------------------------------------------------------------
class LocationComparison(Base):
    __tablename__ = "location_comparisons"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(200), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    category_slug = Column(String(60), default="all_retail")
    location_ids = Column(JSON, nullable=False)  # Up to 5 neighbourhood IDs
    comparison_snapshot = Column(JSON, nullable=False)
    winner_neighbourhood_id = Column(Integer, ForeignKey("neighbourhoods.id"), nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)


# ---------------------------------------------------------------------------
# 20. datasets & 21. dataset_import_history
# ---------------------------------------------------------------------------
class Dataset(Base):
    __tablename__ = "datasets"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False, index=True)
    description = Column(Text, nullable=True)
    file_name = Column(String(255), nullable=True)
    file_format = Column(String(30), nullable=False)  # CSV, XLSX, GEOJSON, SHAPEFILE_ZIP, API_OVERPASS
    file_path = Column(String(500), nullable=True)
    category = Column(String(60), nullable=False)  # boundaries, demographics, business_pois, competitors, sales, transit
    data_classification = Column(String(60), nullable=False)
    source_name = Column(String(220), nullable=False)
    source_url = Column(String(500), nullable=True)
    dataset_vintage = Column(String(80), nullable=False)
    licence = Column(String(120), nullable=True)
    geographical_coverage = Column(String(200), default="Bengaluru Metropolitan Study Area, Karnataka, India")
    crs = Column(String(40), default="EPSG:4326")
    record_count = Column(Integer, default=0)
    valid_record_count = Column(Integer, default=0)
    rejected_record_count = Column(Integer, default=0)
    quality_score = Column(Float, nullable=True)
    validation_summary = Column(JSON, default=dict)
    column_mapping = Column(JSON, default=dict)
    processing_method = Column(Text, nullable=True)
    limitations = Column(Text, nullable=True)
    is_system_dataset = Column(Boolean, default=False)
    status = Column(String(40), default="active")  # preview, active, rejected, deleted
    uploaded_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    collected_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class DatasetImportHistory(Base):
    __tablename__ = "dataset_import_history"

    id = Column(Integer, primary_key=True, index=True)
    dataset_id = Column(Integer, ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False, index=True)
    action = Column(String(60), nullable=False)  # uploaded, validated, imported, rejected, deleted
    status = Column(String(30), nullable=False)  # success, warning, failed
    rows_processed = Column(Integer, default=0)
    rows_accepted = Column(Integer, default=0)
    rows_rejected = Column(Integer, default=0)
    duplicates_found = Column(Integer, default=0)
    missing_values_found = Column(Integer, default=0)
    invalid_geometries_found = Column(Integer, default=0)
    outside_bengaluru_rejected = Column(Integer, default=0)
    log_details = Column(JSON, default=dict)
    performed_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=utcnow)


# ---------------------------------------------------------------------------
# 22. model_registry & 23. model_metrics
# ---------------------------------------------------------------------------
class ModelRegistry(Base):
    __tablename__ = "model_registry"

    id = Column(Integer, primary_key=True, index=True)
    model_name = Column(String(120), nullable=False, index=True)
    model_type = Column(String(80), nullable=False)  # KMeans, DBSCAN, WeightedScoring, RandomForest, XGBoost
    version = Column(String(40), nullable=False)
    status = Column(String(40), nullable=False)  # active, awaiting_training_labels, archived
    purpose = Column(Text, nullable=False)
    hyperparameters = Column(JSON, default=dict)
    feature_columns = Column(JSON, default=list)
    artifact_path = Column(String(500), nullable=True)
    training_rows = Column(Integer, default=0)
    notes = Column(Text, nullable=True)
    trained_at = Column(DateTime, default=utcnow)

    metrics = relationship("ModelMetric", back_populates="model", cascade="all, delete-orphan")


class ModelMetric(Base):
    __tablename__ = "model_metrics"

    id = Column(Integer, primary_key=True, index=True)
    model_id = Column(Integer, ForeignKey("model_registry.id", ondelete="CASCADE"), nullable=False, index=True)
    metric_name = Column(String(80), nullable=False)
    metric_value = Column(Float, nullable=True)
    metric_unit = Column(String(40), nullable=True)
    evaluation_notes = Column(Text, nullable=True)
    recorded_at = Column(DateTime, default=utcnow)

    model = relationship("ModelRegistry", back_populates="metrics")


# ---------------------------------------------------------------------------
# 24. reports, 25. notifications, 26. audit_logs, 27. application_settings
# ---------------------------------------------------------------------------
class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(220), nullable=False)
    report_type = Column(String(80), nullable=False, index=True)
    export_format = Column(String(20), nullable=False)  # pdf, xlsx, csv
    file_path = Column(String(500), nullable=False)
    file_size_bytes = Column(Integer, default=0)
    parameters = Column(JSON, default=dict)
    summary = Column(Text, nullable=True)
    generated_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=utcnow)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    title = Column(String(160), nullable=False)
    message = Column(Text, nullable=False)
    severity = Column(String(30), default="info")  # info, success, warning, critical
    category = Column(String(60), default="system")
    is_read = Column(Boolean, default=False, index=True)
    link_path = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    user_email = Column(String(255), nullable=True)
    action = Column(String(100), nullable=False, index=True)
    resource_type = Column(String(80), nullable=True)
    resource_id = Column(String(80), nullable=True)
    details = Column(JSON, default=dict)
    ip_address = Column(String(64), nullable=True)
    created_at = Column(DateTime, default=utcnow)


class ApplicationSetting(Base):
    __tablename__ = "application_settings"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(100), unique=True, nullable=False, index=True)
    value = Column(JSON, nullable=False)
    description = Column(Text, nullable=True)
    updated_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)
