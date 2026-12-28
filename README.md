# SiteSphere — Bengaluru Business Expansion & Location Intelligence Platform

**Tagline:** *Find the Right Location. Build the Next Successful Store.*

[![Live Demo](https://img.shields.io/badge/Live%20Demo-sitesphere--bengaluru.vercel.app-3267DB?style=for-the-badge)](https://sitesphere-bengaluru.vercel.app)
[![GitHub Repo](https://img.shields.io/badge/GitHub-SiteSphere-17243A?style=for-the-badge&logo=github)](https://github.com/Rashmigowda1206/SiteSphere-Bengaluru-Location-Intelligence-Platform)

## Live Deployment
- **Production App:** [https://sitesphere-bengaluru.vercel.app](https://sitesphere-bengaluru.vercel.app)
- **Interactive Bengaluru GIS Map:** [https://sitesphere-bengaluru.vercel.app/map](https://sitesphere-bengaluru.vercel.app/map)
- **API Health Check:** [https://sitesphere-bengaluru.vercel.app/api/health](https://sitesphere-bengaluru.vercel.app/api/health)
- **Hosting:** Deployed via **Vercel Services** (Vite React SPA + FastAPI Python Serverless Function with pre-seeded Bengaluru SQLite database copied to writable `/tmp` on cold start).

SiteSphere is a full-stack geospatial business intelligence platform built exclusively for **BENGALURU | KARNATAKA | INDIA** (default centre `12.9716°N, 77.5946°E`, zoom `11`).

## Key Features
- **Interactive Bengaluru GIS Explorer (Leaflet + OpenStreetMap)**: 198-ward BBMP choropleths, BBMP 243-ward (2022) reference overlay, Namma Metro lines, H3 resolution 7 spatial grid, Gaussian KDE competitor heatmap, recommended expansion sites, and true metric UTM 43N (`EPSG:32643`) catchment buffer tool.
- **UrbanScope Enterprise UI**: React + TypeScript + Vite + Tailwind CSS + Recharts + TanStack Query across 13 analytical pages.
- **Real Open Bengaluru Datasets**:
  - DataMeet BBMP 198-ward boundaries (2012 vintage) & 243-ward boundaries (2022 KGIS vintage)
  - Official historical Census 2011 & 2001 ward population & households (**8,437,379** residents, **2,102,835** households)
  - Live OpenStreetMap Bengaluru business & civic POIs (retail, supermarkets, grocery, malls, cafes, restaurants, pharmacies, banks, ATMs, fitness, schools, offices, hospitals, parking) + **3,310 BMTC bus stops**
  - Namma Metro stations & lines (`geohacker/namma-metro`)
- **Transparent Analytics & Honest ML**:
  - Weighted Location Suitability Scoring (0–100) with configurable weights and factor-level explainability
  - Unsupervised K-Means neighbourhood segmentation & DBSCAN competitor hotspot clustering (`EPSG:32643`)
  - Supervised ML (Random Forest / XGBoost) transparently registered as `awaiting_training_labels` until real labelled store outcomes are uploaded
- **Data Governance, Validation & Reporting**:
  - Strict Bengaluru bounding-box filter rejecting non-Bengaluru coordinates on CSV/XLSX/GeoJSON/Shapefile ZIP uploads
  - Downloadable PDF, Excel (`.xlsx`), and CSV reports covering 7 analytical report types
  - JWT Authentication + Role-Based Access Control (Administrator, Analyst, Viewer) + Audit Logs

## Quick Start (Docker Compose — PostgreSQL 16 + PostGIS 3.4)
```bash
cp .env.example .env
docker compose up --build
```
- Frontend (Nginx): `http://localhost`
- Backend API Docs: `http://localhost:8000/docs`

## Local Development Run (SQLite + Shapely Fallback)
When PostgreSQL/Docker is not installed locally, SiteSphere automatically runs against SQLite with full Shapely/GeoPandas/PyProj spatial analytics:
```bash
# Backend
cd backend
pip install -r requirements.txt
python -m app.database.seed_pipeline
uvicorn app.main:app --reload --port 8000

# Frontend (new terminal)
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

## Seeded Local Accounts
| Role | Email | Password |
|---|---|---|
| Administrator | `admin@sitesphere.in` | `Admin@SiteSphere2026!` |
| Analyst | `analyst@sitesphere.in` | `Analyst@SiteSphere2026!` |
| Viewer | `viewer@sitesphere.in` | `Viewer@SiteSphere2026!` |

## Important Dataset Disclosures
- **Census 2011 is historical**, not current 2026 population.
- **Purchasing power & demand indices** are clearly labelled open-data proxies (0–100), not verified household INR income or measured retail sales.
- **OpenStreetMap POI coverage** is crowd-mapped and may be incomplete; field verification is recommended prior to lease decisions.
- **BBMP 198-ward (2012) and 243-ward (2022) systems** are stored separately and never joined solely by ward number.
