# SiteSphere — Complete Technical Documentation

## 1. Project Overview
SiteSphere is a single-city geospatial location intelligence SaaS platform designed exclusively for **Bengaluru, Karnataka, India** (`12.9716°N, 77.5946°E`, zoom `11`). It combines municipal boundaries, historical Census 2011/2001 demographics, OpenStreetMap commercial & transit POIs, Namma Metro infrastructure, and weighted multi-criteria scoring to help retailers evaluate expansion opportunities.

## 2. System Architecture
```
[React + TypeScript + Leaflet + Recharts]  <-- /api -->  [FastAPI + SQLAlchemy + GeoPandas + Scikit-learn]
                                                                    |
                                                 +------------------+------------------+
                                                 |                                     |
                                    [PostgreSQL 16 + PostGIS 3.4]        [SQLite + Shapely Fallback]
                                     (Docker / Production DDL)            (Local Dev when no Docker)
```

## 3. Technology Stack
- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS (UrbanScope theme), React Router, Recharts, Leaflet / React Leaflet, Leaflet.heat, Lucide React, TanStack Query, Axios.
- **Backend**: Python 3.13, FastAPI, SQLAlchemy 2.0, Pydantic v2, Pandas, NumPy, SciPy, PyJWT, bcrypt.
- **Geospatial**: GeoPandas, Shapely, PyProj (`EPSG:4326` ↔ `EPSG:32643`), H3 (res 7), NetworkX.
- **Machine Learning**: Scikit-learn (K-Means, DBSCAN, StandardScaler, Silhouette Score), XGBoost (ready), Joblib.
- **Exports**: ReportLab (PDF), OpenPyXL (Excel `.xlsx`), CSV.
- **Deployment**: Docker, Docker Compose, Nginx, Alembic, `.env.example`.

## 4. Database Design (27 Tables)
All 27 tables are implemented in `backend/app/models/entities.py` and in production PostGIS DDL at `backend/app/database/postgres_postgis_schema.sql` with native `GEOMETRY(..., 4326)` columns, `GIST` spatial indexes, and `CHECK` constraints enforcing Bengaluru-only coordinates (`12.78–13.19°N`, `77.41–77.84°E`).

## 5. Dataset Sources & 6. Data Collection Methodology
1. **BBMP 198 Ward Boundaries (2012)**: DataMeet Municipal Spatial Data (`BBMP_oldWards.geojson`, CC BY-SA 2.5 India). Note: shapefile's `AREA_SQ_KM` attribute contained unit errors summing to 35,243 km²; SiteSphere recomputes true polygon area in `EPSG:32643` (~709 km²).
2. **BBMP 243 Ward Boundaries (2022)**: DataMeet / KSRSAC KGIS (`BBMP.geojson`). Stored separately with `boundary_type='BBMP_WARD_243_2022'`.
3. **Census 2011 & 2001 Ward Demographics**: Official BBMP 198-ward compilation (`datasets/demographics/bbmp_198_census_2011_official.csv`, 8,437,379 residents in 2011; 5,839,653 in 2001; 2,102,835 households).
4. **OpenStreetMap Business & Civic POIs**: Overpass API query bounded strictly to Bengaluru (`12.830–13.146°N, 77.458–77.788°E`).
5. **Namma Metro**: `geohacker/namma-metro` GeoJSON (10 line geometries, 123 station/feature points).
6. **BMTC Bus Stops**: Overpass API extract (`3,310` bus stops).

## 7. Bengaluru Geographical Coverage
- Study area envelope: `12.7800°N–13.1900°N`, `77.4100°E–77.8400°E`.
- Five zones: Central, East, South, North, and West Bengaluru.
- Non-Bengaluru coordinates are rejected at both `/api/geo/buffer` and `/api/datasets/upload`.

## 8. Geospatial Methodology
- Web mapping & storage CRS: `EPSG:4326` (WGS84).
- Planar metric CRS: `EPSG:32643` (WGS84 / UTM Zone 43N) for areas (`km²`), buffers, nearest-metro distances, and DBSCAN clustering (`eps=600 m`).
- All distances are explicitly labelled `straight_line_utm43n`, never confused with road-network drive times.
- Spatial joins use `geopandas.sjoin` (`predicate="intersects"`).
- Heatmaps use SciPy Gaussian Kernel Density Estimation (Scott bandwidth).
- Hexagonal aggregation uses Uber H3 Resolution 7 (~5.16 km² cells).

## 9. Location Scoring Methodology
`Score = 0.20*Population + 0.20*PurchasingProxy + 0.15*CompetitionOpportunity + 0.15*Accessibility + 0.10*CommercialActivity + 0.15*Demand + 0.05*NetworkExpansion`
Normalized 0–100 via 97th-percentile clipping. Categories: 80–100 Excellent Opportunity, 65–79 High Potential, 45–64 Moderate Potential, 0–44 Low Potential.

## 10. Machine Learning Methodology
- **K-Means Clustering**: Segments 198 BBMP wards using standardized demographic, commercial, competitor, and transit features; persists real Silhouette Score and cluster sizes.
- **DBSCAN**: Clusters competitor POIs in `EPSG:32643` metric metres (`eps=600 m`, `min_samples=5`).
- **Random Forest & XGBoost**: Intentionally registered as `awaiting_training_labels` — zero accuracy/R²/F1 numbers are fabricated without verified store performance outcome data.

## 11. API Documentation
Auto-generated interactive OpenAPI/Swagger UI available at `http://localhost:8000/docs`.

## 12. Installation & 13. Deployment Guide
See root `README.md`, `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, and `frontend/nginx.conf`.

## 14. Testing Report
Automated pytest suite in `backend/app/tests/test_sitesphere.py` covers authentication, RBAC, Bengaluru-only search/map/layer invariants, buffer checks, non-Bengaluru upload rejection, scoring, comparison, ML honesty, and PDF/XLSX/CSV report exports.

## 15. Known Limitations
- Census 2011 is historical, not current population.
- Neighbourhood income INR values are unavailable in open data; proxy indices (0–100) are used.
- Age pyramids, ward-level literacy, and household assets (HH-14) are unavailable in the bundled extract.
- Crowd-mapped OpenStreetMap POIs may omit businesses or retain closed outlets.
- Straight-line UTM 43N distances do not capture Bengaluru traffic congestion or road routing.
