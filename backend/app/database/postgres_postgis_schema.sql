-- =============================================================================
-- SiteSphere: Bengaluru Business Expansion & Location Intelligence Platform
-- Production PostgreSQL 16 + PostGIS 3.4 Schema DDL
-- Spatial Reference: EPSG:4326 (WGS84 storage) | Analytics: EPSG:32643 (UTM 43N)
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS postgis_topology;

-- 1. roles
CREATE TABLE IF NOT EXISTS roles (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) UNIQUE NOT NULL,
    description TEXT,
    permissions JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 2. users
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    organization VARCHAR(150),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    role_id INTEGER NOT NULL REFERENCES roles(id),
    last_login_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 3. administrative_boundaries (with native PostGIS geometry + GiST index)
CREATE TABLE IF NOT EXISTS administrative_boundaries (
    id SERIAL PRIMARY KEY,
    boundary_code VARCHAR(80) NOT NULL,
    boundary_name VARCHAR(150) NOT NULL,
    boundary_type VARCHAR(60) NOT NULL,
    boundary_vintage VARCHAR(40) NOT NULL,
    source_name VARCHAR(180) NOT NULL,
    source_url VARCHAR(500),
    crs VARCHAR(32) NOT NULL DEFAULT 'EPSG:4326',
    licence VARCHAR(120),
    data_classification VARCHAR(60) NOT NULL DEFAULT 'OPEN DATA',
    area_sq_km DOUBLE PRECISION,
    centroid_lat DOUBLE PRECISION,
    centroid_lon DOUBLE PRECISION,
    geom GEOMETRY(MultiPolygon, 4326),
    geometry_geojson TEXT NOT NULL,
    geometry_wkt TEXT,
    properties JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT uq_boundary_type_code UNIQUE (boundary_type, boundary_code)
);
CREATE INDEX IF NOT EXISTS idx_admin_boundaries_geom ON administrative_boundaries USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_admin_boundaries_type_vintage ON administrative_boundaries (boundary_type, boundary_vintage);

-- 4. neighbourhoods
CREATE TABLE IF NOT EXISTS neighbourhoods (
    id SERIAL PRIMARY KEY,
    code VARCHAR(60) UNIQUE NOT NULL,
    name VARCHAR(150) NOT NULL,
    ward_no VARCHAR(30),
    boundary_vintage VARCHAR(40) NOT NULL DEFAULT 'BBMP 198 Wards (2012)',
    zone VARCHAR(60) NOT NULL,
    assembly_constituency VARCHAR(120),
    city VARCHAR(60) NOT NULL DEFAULT 'Bengaluru',
    state VARCHAR(60) NOT NULL DEFAULT 'Karnataka',
    country VARCHAR(60) NOT NULL DEFAULT 'India',
    is_featured_hub BOOLEAN DEFAULT FALSE,
    localities_aliases JSONB DEFAULT '[]'::jsonb,
    centroid_lat DOUBLE PRECISION NOT NULL CHECK (centroid_lat BETWEEN 12.78 AND 13.19),
    centroid_lon DOUBLE PRECISION NOT NULL CHECK (centroid_lon BETWEEN 77.41 AND 77.84),
    area_sq_km DOUBLE PRECISION NOT NULL CHECK (area_sq_km > 0),
    boundary_id INTEGER REFERENCES administrative_boundaries(id),
    geom GEOMETRY(MultiPolygon, 4326),
    centroid_geom GEOMETRY(Point, 4326),
    geometry_geojson TEXT,
    data_classification VARCHAR(60) NOT NULL DEFAULT 'OPEN DATA',
    data_quality_score DOUBLE PRECISION DEFAULT 80.0,
    data_quality_notes TEXT,
    source_name VARCHAR(180) DEFAULT 'DataMeet Municipal Spatial Data',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT ck_neighbourhood_bengaluru_only CHECK (city = 'Bengaluru' AND state = 'Karnataka' AND country = 'India')
);
CREATE INDEX IF NOT EXISTS idx_neighbourhoods_geom ON neighbourhoods USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_neighbourhoods_centroid ON neighbourhoods USING GIST (centroid_geom);
CREATE INDEX IF NOT EXISTS idx_neighbourhoods_zone ON neighbourhoods (zone);

-- 5. geographic_grids (H3 hexagonal spatial grid)
CREATE TABLE IF NOT EXISTS geographic_grids (
    id SERIAL PRIMARY KEY,
    h3_index VARCHAR(32) UNIQUE NOT NULL,
    resolution INTEGER NOT NULL DEFAULT 7,
    center_lat DOUBLE PRECISION NOT NULL,
    center_lon DOUBLE PRECISION NOT NULL,
    area_sq_km DOUBLE PRECISION NOT NULL,
    neighbourhood_id INTEGER REFERENCES neighbourhoods(id),
    zone VARCHAR(60),
    business_count INTEGER DEFAULT 0,
    competitor_count INTEGER DEFAULT 0,
    transit_stop_count INTEGER DEFAULT 0,
    estimated_pop_density DOUBLE PRECISION DEFAULT 0.0,
    demand_index DOUBLE PRECISION DEFAULT 0.0,
    suitability_index DOUBLE PRECISION DEFAULT 0.0,
    saturation_index DOUBLE PRECISION DEFAULT 0.0,
    geom GEOMETRY(Polygon, 4326),
    geometry_geojson TEXT NOT NULL,
    data_classification VARCHAR(60) NOT NULL DEFAULT 'ESTIMATED DATA',
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_geo_grids_geom ON geographic_grids USING GIST (geom);

-- 6. population_records
CREATE TABLE IF NOT EXISTS population_records (
    id SERIAL PRIMARY KEY,
    neighbourhood_id INTEGER NOT NULL REFERENCES neighbourhoods(id),
    reference_year INTEGER NOT NULL,
    vintage_label VARCHAR(80) NOT NULL,
    is_historical BOOLEAN NOT NULL DEFAULT TRUE,
    is_estimate BOOLEAN NOT NULL DEFAULT FALSE,
    total_population INTEGER NOT NULL CHECK (total_population >= 0),
    male_population INTEGER,
    female_population INTEGER,
    households INTEGER,
    avg_household_size DOUBLE PRECISION,
    population_density_per_sq_km DOUBLE PRECISION,
    sc_population INTEGER,
    st_population INTEGER,
    methodology TEXT,
    source_name VARCHAR(180) NOT NULL,
    data_classification VARCHAR(60) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_pop_nbhd_year ON population_records (neighbourhood_id, reference_year);

-- 7. demographic_records
CREATE TABLE IF NOT EXISTS demographic_records (
    id SERIAL PRIMARY KEY,
    neighbourhood_id INTEGER NOT NULL REFERENCES neighbourhoods(id),
    reference_year INTEGER NOT NULL,
    vintage_label VARCHAR(80) NOT NULL,
    sex_ratio_f_per_1000_m DOUBLE PRECISION,
    literacy_rate_pct DOUBLE PRECISION,
    workforce_participation_pct DOUBLE PRECISION,
    sc_share_pct DOUBLE PRECISION,
    st_share_pct DOUBLE PRECISION,
    residential_concentration_index DOUBLE PRECISION,
    age_distribution JSONB DEFAULT '{}'::jsonb,
    household_assets JSONB DEFAULT '{}'::jsonb,
    source_name VARCHAR(180) NOT NULL,
    data_classification VARCHAR(60) NOT NULL,
    limitations_note TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 8. income_indicators
CREATE TABLE IF NOT EXISTS income_indicators (
    id SERIAL PRIMARY KEY,
    neighbourhood_id INTEGER NOT NULL REFERENCES neighbourhoods(id),
    reference_year INTEGER NOT NULL,
    indicator_name VARCHAR(120) NOT NULL,
    purchasing_power_proxy_score DOUBLE PRECISION NOT NULL CHECK (purchasing_power_proxy_score BETWEEN 0 AND 100),
    estimated_affluence_tier VARCHAR(50) NOT NULL,
    proxy_components JSONB DEFAULT '{}'::jsonb,
    is_proxy BOOLEAN NOT NULL DEFAULT TRUE,
    median_household_income_inr DOUBLE PRECISION,
    methodology TEXT NOT NULL,
    limitations_note TEXT NOT NULL,
    source_name VARCHAR(180) NOT NULL,
    data_classification VARCHAR(60) NOT NULL DEFAULT 'ESTIMATED DATA',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 9. business_categories
CREATE TABLE IF NOT EXISTS business_categories (
    id SERIAL PRIMARY KEY,
    slug VARCHAR(60) UNIQUE NOT NULL,
    name VARCHAR(100) NOT NULL,
    group_name VARCHAR(60) NOT NULL,
    osm_tags JSONB DEFAULT '[]'::jsonb,
    description TEXT,
    icon_name VARCHAR(50) DEFAULT 'store'
);

-- 10. business_locations
CREATE TABLE IF NOT EXISTS business_locations (
    id SERIAL PRIMARY KEY,
    external_id VARCHAR(120) UNIQUE,
    name VARCHAR(220) NOT NULL,
    category_slug VARCHAR(60) NOT NULL REFERENCES business_categories(slug),
    subcategory VARCHAR(80),
    brand VARCHAR(120),
    address VARCHAR(350),
    neighbourhood_id INTEGER REFERENCES neighbourhoods(id),
    zone VARCHAR(60),
    latitude DOUBLE PRECISION NOT NULL CHECK (latitude BETWEEN 12.78 AND 13.19),
    longitude DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN 77.41 AND 77.84),
    geom GEOMETRY(Point, 4326),
    is_complementary BOOLEAN DEFAULT TRUE,
    is_shopping_centre BOOLEAN DEFAULT FALSE,
    is_commercial_anchor BOOLEAN DEFAULT FALSE,
    is_verified BOOLEAN DEFAULT FALSE,
    source_name VARCHAR(180) DEFAULT 'OpenStreetMap (Overpass API)',
    osm_last_edited VARCHAR(40),
    data_classification VARCHAR(60) NOT NULL DEFAULT 'OPEN DATA',
    raw_tags JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_biz_geom ON business_locations USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_biz_category_nbhd ON business_locations (category_slug, neighbourhood_id);

-- 11. competitor_locations
CREATE TABLE IF NOT EXISTS competitor_locations (
    id SERIAL PRIMARY KEY,
    business_location_id INTEGER REFERENCES business_locations(id),
    external_id VARCHAR(120) UNIQUE,
    name VARCHAR(220) NOT NULL,
    category_slug VARCHAR(60) NOT NULL REFERENCES business_categories(slug),
    brand VARCHAR(120),
    neighbourhood_id INTEGER REFERENCES neighbourhoods(id),
    zone VARCHAR(60),
    latitude DOUBLE PRECISION NOT NULL CHECK (latitude BETWEEN 12.78 AND 13.19),
    longitude DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN 77.41 AND 77.84),
    geom GEOMETRY(Point, 4326),
    cluster_id INTEGER,
    verification_status VARCHAR(40) NOT NULL DEFAULT 'unverified_osm',
    is_active_assumed BOOLEAN DEFAULT TRUE,
    last_verified_at TIMESTAMPTZ,
    source_name VARCHAR(180) DEFAULT 'OpenStreetMap (Overpass API)',
    data_classification VARCHAR(60) NOT NULL DEFAULT 'OPEN DATA',
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_comp_geom ON competitor_locations USING GIST (geom);
CREATE INDEX IF NOT EXISTS idx_comp_cat_nbhd ON competitor_locations (category_slug, neighbourhood_id);

-- 12. store_locations
CREATE TABLE IF NOT EXISTS store_locations (
    id SERIAL PRIMARY KEY,
    store_code VARCHAR(60) UNIQUE,
    name VARCHAR(180) NOT NULL,
    category_slug VARCHAR(60) REFERENCES business_categories(slug),
    neighbourhood_id INTEGER REFERENCES neighbourhoods(id),
    latitude DOUBLE PRECISION NOT NULL CHECK (latitude BETWEEN 12.78 AND 13.19),
    longitude DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN 77.41 AND 77.84),
    geom GEOMETRY(Point, 4326),
    opened_date VARCHAR(30),
    monthly_revenue_inr DOUBLE PRECISION,
    status VARCHAR(30) DEFAULT 'active',
    source_name VARCHAR(180) DEFAULT 'User Entry',
    data_classification VARCHAR(60) NOT NULL DEFAULT 'USER-UPLOADED DATA',
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_store_geom ON store_locations USING GIST (geom);

-- 13. candidate_sites
CREATE TABLE IF NOT EXISTS candidate_sites (
    id SERIAL PRIMARY KEY,
    code VARCHAR(80) UNIQUE NOT NULL,
    name VARCHAR(200) NOT NULL,
    neighbourhood_id INTEGER NOT NULL REFERENCES neighbourhoods(id),
    zone VARCHAR(60) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL CHECK (latitude BETWEEN 12.78 AND 13.19),
    longitude DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN 77.41 AND 77.84),
    geom GEOMETRY(Point, 4326),
    site_origin VARCHAR(60) NOT NULL,
    target_category_slug VARCHAR(60) REFERENCES business_categories(slug),
    nearest_existing_store_km DOUBLE PRECISION,
    nearest_competitor_km DOUBLE PRECISION,
    competitors_within_1km INTEGER DEFAULT 0,
    complementary_within_1km INTEGER DEFAULT 0,
    data_classification VARCHAR(60) NOT NULL DEFAULT 'ESTIMATED DATA',
    source_name VARCHAR(180),
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_candidate_geom ON candidate_sites USING GIST (geom);

-- 14. datasets
CREATE TABLE IF NOT EXISTS datasets (
    id SERIAL PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    description TEXT,
    file_name VARCHAR(255),
    file_format VARCHAR(30) NOT NULL,
    file_path VARCHAR(500),
    category VARCHAR(60) NOT NULL,
    data_classification VARCHAR(60) NOT NULL,
    source_name VARCHAR(220) NOT NULL,
    source_url VARCHAR(500),
    dataset_vintage VARCHAR(80) NOT NULL,
    licence VARCHAR(120),
    geographical_coverage VARCHAR(200) DEFAULT 'Bengaluru Metropolitan Study Area, Karnataka, India',
    crs VARCHAR(40) DEFAULT 'EPSG:4326',
    record_count INTEGER DEFAULT 0,
    valid_record_count INTEGER DEFAULT 0,
    rejected_record_count INTEGER DEFAULT 0,
    quality_score DOUBLE PRECISION,
    validation_summary JSONB DEFAULT '{}'::jsonb,
    column_mapping JSONB DEFAULT '{}'::jsonb,
    processing_method TEXT,
    limitations TEXT,
    is_system_dataset BOOLEAN DEFAULT FALSE,
    status VARCHAR(40) DEFAULT 'active',
    uploaded_by INTEGER REFERENCES users(id),
    collected_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 15. purchasing_records
CREATE TABLE IF NOT EXISTS purchasing_records (
    id SERIAL PRIMARY KEY,
    neighbourhood_id INTEGER REFERENCES neighbourhoods(id),
    store_location_id INTEGER REFERENCES store_locations(id),
    period_start VARCHAR(20) NOT NULL,
    period_end VARCHAR(20) NOT NULL,
    category_slug VARCHAR(60),
    transaction_count INTEGER,
    total_sales_inr DOUBLE PRECISION,
    avg_basket_size_inr DOUBLE PRECISION,
    source_name VARCHAR(180) NOT NULL,
    dataset_id INTEGER REFERENCES datasets(id),
    data_classification VARCHAR(60) NOT NULL DEFAULT 'USER-UPLOADED DATA',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 16. demand_indicators
CREATE TABLE IF NOT EXISTS demand_indicators (
    id SERIAL PRIMARY KEY,
    neighbourhood_id INTEGER NOT NULL REFERENCES neighbourhoods(id),
    category_slug VARCHAR(60) NOT NULL DEFAULT 'all_retail',
    is_measured_demand BOOLEAN NOT NULL DEFAULT FALSE,
    estimated_demand_score DOUBLE PRECISION NOT NULL,
    measured_demand_score DOUBLE PRECISION,
    population_factor DOUBLE PRECISION DEFAULT 0.0,
    purchasing_proxy_factor DOUBLE PRECISION DEFAULT 0.0,
    commercial_activity_factor DOUBLE PRECISION DEFAULT 0.0,
    accessibility_factor DOUBLE PRECISION DEFAULT 0.0,
    demand_gap_score DOUBLE PRECISION DEFAULT 0.0,
    methodology TEXT NOT NULL,
    limitations_note TEXT NOT NULL,
    data_classification VARCHAR(60) NOT NULL DEFAULT 'ESTIMATED DATA',
    computed_at TIMESTAMPTZ DEFAULT NOW()
);

-- 17. accessibility_metrics
CREATE TABLE IF NOT EXISTS accessibility_metrics (
    id SERIAL PRIMARY KEY,
    neighbourhood_id INTEGER NOT NULL REFERENCES neighbourhoods(id),
    distance_to_nearest_metro_km DOUBLE PRECISION,
    nearest_metro_station_name VARCHAR(150),
    bus_stops_within_1km INTEGER DEFAULT 0,
    bus_stops_within_2km INTEGER DEFAULT 0,
    transit_stops_in_ward INTEGER DEFAULT 0,
    parking_pois_within_1km INTEGER DEFAULT 0,
    distance_to_city_center_km DOUBLE PRECISION,
    distance_type VARCHAR(40) NOT NULL DEFAULT 'straight_line_utm43n',
    accessibility_score DOUBLE PRECISION NOT NULL,
    notes TEXT,
    computed_at TIMESTAMPTZ DEFAULT NOW()
);

-- 18. suitability_scores
CREATE TABLE IF NOT EXISTS suitability_scores (
    id SERIAL PRIMARY KEY,
    neighbourhood_id INTEGER NOT NULL REFERENCES neighbourhoods(id),
    candidate_site_id INTEGER REFERENCES candidate_sites(id),
    category_slug VARCHAR(60) NOT NULL DEFAULT 'all_retail',
    total_score DOUBLE PRECISION NOT NULL CHECK (total_score BETWEEN 0 AND 100),
    category_label VARCHAR(50) NOT NULL,
    population_score DOUBLE PRECISION NOT NULL,
    purchasing_power_score DOUBLE PRECISION NOT NULL,
    competition_opportunity_score DOUBLE PRECISION NOT NULL,
    accessibility_score DOUBLE PRECISION NOT NULL,
    commercial_activity_score DOUBLE PRECISION NOT NULL,
    demand_score DOUBLE PRECISION NOT NULL,
    network_expansion_score DOUBLE PRECISION NOT NULL,
    weights_used JSONB NOT NULL,
    contributions JSONB NOT NULL,
    strengths JSONB DEFAULT '[]'::jsonb,
    weaknesses JSONB DEFAULT '[]'::jsonb,
    data_quality_warnings JSONB DEFAULT '[]'::jsonb,
    scoring_version VARCHAR(30) NOT NULL DEFAULT 'v1.0-weighted',
    market_segment VARCHAR(80),
    data_classification VARCHAR(60) NOT NULL DEFAULT 'ESTIMATED DATA',
    calculated_at TIMESTAMPTZ DEFAULT NOW()
);

-- 19. location_recommendations
CREATE TABLE IF NOT EXISTS location_recommendations (
    id SERIAL PRIMARY KEY,
    neighbourhood_id INTEGER NOT NULL REFERENCES neighbourhoods(id),
    candidate_site_id INTEGER REFERENCES candidate_sites(id),
    category_slug VARCHAR(60) NOT NULL DEFAULT 'all_retail',
    rank INTEGER NOT NULL,
    suitability_score DOUBLE PRECISION NOT NULL,
    opportunity_type VARCHAR(80) NOT NULL,
    headline VARCHAR(220) NOT NULL,
    rationale TEXT NOT NULL,
    cannibalization_risk VARCHAR(40) NOT NULL DEFAULT 'Not Assessed (No Own Stores)',
    recommended_action TEXT,
    data_classification VARCHAR(60) NOT NULL DEFAULT 'ESTIMATED DATA',
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 20. location_comparisons
CREATE TABLE IF NOT EXISTS location_comparisons (
    id SERIAL PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    user_id INTEGER REFERENCES users(id),
    category_slug VARCHAR(60) DEFAULT 'all_retail',
    location_ids JSONB NOT NULL,
    comparison_snapshot JSONB NOT NULL,
    winner_neighbourhood_id INTEGER REFERENCES neighbourhoods(id),
    notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 21. dataset_import_history
CREATE TABLE IF NOT EXISTS dataset_import_history (
    id SERIAL PRIMARY KEY,
    dataset_id INTEGER NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
    action VARCHAR(60) NOT NULL,
    status VARCHAR(30) NOT NULL,
    rows_processed INTEGER DEFAULT 0,
    rows_accepted INTEGER DEFAULT 0,
    rows_rejected INTEGER DEFAULT 0,
    duplicates_found INTEGER DEFAULT 0,
    missing_values_found INTEGER DEFAULT 0,
    invalid_geometries_found INTEGER DEFAULT 0,
    outside_bengaluru_rejected INTEGER DEFAULT 0,
    log_details JSONB DEFAULT '{}'::jsonb,
    performed_by INTEGER REFERENCES users(id),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 22. model_registry
CREATE TABLE IF NOT EXISTS model_registry (
    id SERIAL PRIMARY KEY,
    model_name VARCHAR(120) NOT NULL,
    model_type VARCHAR(80) NOT NULL,
    version VARCHAR(40) NOT NULL,
    status VARCHAR(40) NOT NULL,
    purpose TEXT NOT NULL,
    hyperparameters JSONB DEFAULT '{}'::jsonb,
    feature_columns JSONB DEFAULT '[]'::jsonb,
    artifact_path VARCHAR(500),
    training_rows INTEGER DEFAULT 0,
    notes TEXT,
    trained_at TIMESTAMPTZ DEFAULT NOW()
);

-- 23. model_metrics
CREATE TABLE IF NOT EXISTS model_metrics (
    id SERIAL PRIMARY KEY,
    model_id INTEGER NOT NULL REFERENCES model_registry(id) ON DELETE CASCADE,
    metric_name VARCHAR(80) NOT NULL,
    metric_value DOUBLE PRECISION,
    metric_unit VARCHAR(40),
    evaluation_notes TEXT,
    recorded_at TIMESTAMPTZ DEFAULT NOW()
);

-- 24. reports
CREATE TABLE IF NOT EXISTS reports (
    id SERIAL PRIMARY KEY,
    title VARCHAR(220) NOT NULL,
    report_type VARCHAR(80) NOT NULL,
    export_format VARCHAR(20) NOT NULL,
    file_path VARCHAR(500) NOT NULL,
    file_size_bytes INTEGER DEFAULT 0,
    parameters JSONB DEFAULT '{}'::jsonb,
    summary TEXT,
    generated_by INTEGER REFERENCES users(id),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 25. notifications
CREATE TABLE IF NOT EXISTS notifications (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id),
    title VARCHAR(160) NOT NULL,
    message TEXT NOT NULL,
    severity VARCHAR(30) DEFAULT 'info',
    category VARCHAR(60) DEFAULT 'system',
    is_read BOOLEAN DEFAULT FALSE,
    link_path VARCHAR(200),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 26. audit_logs
CREATE TABLE IF NOT EXISTS audit_logs (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id),
    user_email VARCHAR(255),
    action VARCHAR(100) NOT NULL,
    resource_type VARCHAR(80),
    resource_id VARCHAR(80),
    details JSONB DEFAULT '{}'::jsonb,
    ip_address VARCHAR(64),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 27. application_settings
CREATE TABLE IF NOT EXISTS application_settings (
    id SERIAL PRIMARY KEY,
    key VARCHAR(100) UNIQUE NOT NULL,
    value JSONB NOT NULL,
    description TEXT,
    updated_by INTEGER REFERENCES users(id),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
