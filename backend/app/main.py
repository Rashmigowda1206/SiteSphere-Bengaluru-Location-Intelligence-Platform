"""SiteSphere FastAPI Application Entrypoint."""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from app.core.bengaluru import DEFAULT_CENTER_LAT, DEFAULT_CENTER_LON, DEFAULT_ZOOM, LOCATION_LABEL
from app.core.config import settings
from app.database.session import Base, engine
from app.api import auth, dashboard, geo, analytics_routes, decision_routes, data_routes


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        Base.metadata.create_all(bind=engine)
    except Exception:
        pass
    yield


app = FastAPI(
    title="SiteSphere API",
    description="Bengaluru Business Expansion & Location Intelligence Platform — Geospatial, Demographic, Competitor, Demand, Scoring & ML API.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(GZipMiddleware, minimum_size=1024)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routers
prefix = settings.API_V1_PREFIX
app.include_router(auth.router, prefix=prefix)
app.include_router(dashboard.router, prefix=prefix)
app.include_router(geo.router, prefix=prefix)
app.include_router(analytics_routes.router, prefix=prefix)
app.include_router(decision_routes.router, prefix=prefix)
app.include_router(data_routes.router, prefix=prefix)


@app.get("/api/health")
def health():
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "tagline": settings.PROJECT_TAGLINE,
        "location_label": LOCATION_LABEL,
        "center": {"lat": DEFAULT_CENTER_LAT, "lon": DEFAULT_CENTER_LON, "zoom": DEFAULT_ZOOM},
        "database_mode": "postgresql_postgis" if settings.is_postgres else "sqlite_shapely_fallback",
    }
