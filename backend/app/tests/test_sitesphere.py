"""Comprehensive SiteSphere API & Critical Bengaluru Geographical Test Suite.

Covers all 15 workflows requested in Prompt Section 22:
  1. Registration  2. Login  3. Bengaluru map metadata & bounds  4. Neighbourhood search
  5. Map layer switching  6. Dataset upload  7. Dataset validation (rejecting non-Bengaluru)
  8. Spatial buffer analysis  9. Competitor clustering (DBSCAN)  10. Demographic analysis
 11. Location suitability calculation  12. Expansion recommendations  13. Site comparison
 14. Report generation (PDF)  15. CSV & Excel export
"""
import io
import uuid
import pytest
from fastapi.testclient import TestClient

from app.core.bengaluru import BENGALURU_BBOX, is_within_bengaluru
from app.main import app

client = TestClient(app)


@pytest.fixture(scope="module")
def admin_headers():
    res = client.post("/api/auth/login", json={"email": "admin@sitesphere.in", "password": "Admin@SiteSphere2026!"})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_01_health_and_bengaluru_lock():
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["location_label"] == "BENGALURU | KARNATAKA | INDIA"
    assert abs(body["center"]["lat"] - 12.9716) < 0.001
    assert abs(body["center"]["lon"] - 77.5946) < 0.001
    assert body["center"]["zoom"] == 11


def test_02_register_login_logout_me():
    email = f"test_{uuid.uuid4().hex[:8]}@sitesphere.in"
    reg = client.post("/api/auth/register", json={
        "email": email, "full_name": "Test Analyst", "password": "SecurePassword123!", "role": "Analyst"
    })
    assert reg.status_code == 201, reg.text
    tok = reg.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"})
    assert me.status_code == 200
    assert me.json()["email"] == email
    # Ensure self-registration never escalates to Administrator
    assert me.json()["role"] in ("Analyst", "Viewer")
    out = client.post("/api/auth/logout")
    assert out.status_code == 200


def test_03_bengaluru_map_metadata_and_layers():
    meta = client.get("/api/geo/bengaluru")
    assert meta.status_code == 200
    m = meta.json()
    assert m["city"] == "Bengaluru"
    assert m["study_area_sq_km"] > 650.0  # BBMP is ~709 km²
    assert len(m["boundary_vintages"]) == 2

    # Switch across multiple core map layers
    for layer in ["suitability_score", "population_density", "income_affluence", "demand_potential",
                  "market_saturation", "accessibility", "recommended_sites", "competitors",
                  "shopping_centres", "competitor_heatmap", "h3_grid", "bbmp_243_overlay", "metro_lines"]:
        r = client.get("/api/geo/layers", params={"layer": layer, "limit": 200})
        assert r.status_code == 200, f"Layer {layer} failed: {r.text}"
        data = r.json()
        if data["type"] == "FeatureCollection":
            # Critical geo test: EVERY returned Point must lie strictly inside Bengaluru
            for f in data["features"][:100]:
                if f["geometry"]["type"] == "Point":
                    lon, lat = f["geometry"]["coordinates"][:2]
                    assert is_within_bengaluru(lat, lon), f"Non-Bengaluru point leaked in {layer}: {lat}, {lon}"


def test_04_search_restricted_to_bengaluru():
    for area in ["Koramangala", "Indiranagar", "Whitefield", "Jayanagar", "Hebbal", "Malleshwaram"]:
        r = client.get("/api/geo/search", params={"q": area})
        assert r.status_code == 200
        items = r.json()["results"]
        assert len(items) >= 1, f"Expected Bengaluru search match for {area}"
        for it in items:
            assert is_within_bengaluru(it["lat"], it["lon"])

    # Unrelated cities must NOT appear
    for foreign in ["Mumbai", "Delhi", "London", "Tokyo"]:
        r = client.get("/api/geo/search", params={"q": foreign})
        assert r.status_code == 200
        assert len(r.json()["results"]) == 0, f"Unexpected match for non-Bengaluru city: {foreign}"


def test_05_dashboard_overview_and_insights():
    ov = client.get("/api/dashboard/overview")
    assert ov.status_code == 200
    k = ov.json()["kpis"]
    assert k["total_analysed_locations"] == 198
    assert k["existing_competitor_stores"] > 1000
    assert 8_000_000 <= k["historical_pop_2011"] <= 9_000_000
    assert k["analysed_bengaluru_coverage_sq_km"] > 650

    ins = client.get("/api/dashboard/insights")
    assert ins.status_code == 200
    assert len(ins.json()["insights"]) >= 3


def test_06_demographics_and_honest_disclosures():
    r = client.get("/api/demographics")
    assert r.status_code == 200
    d = r.json()
    assert "historical" in d["vintage_disclosure"].lower()
    assert d["summary"]["total_wards"] == 198
    assert d["summary"]["total_households_2011"] > 2_000_000
    assert all(item["median_income_inr"] is None for item in d["items"][:20])


def test_07_competition_and_dbscan_clustering():
    comp = client.get("/api/competition", params={"category": "cafe"})
    assert comp.status_code == 200
    assert comp.json()["total"] > 50
    cl = client.get("/api/competition/clusters")
    assert cl.status_code == 200
    assert cl.json()["num_clusters"] >= 1


def test_08_spatial_buffer_analysis_and_non_bengaluru_rejection():
    ok = client.get("/api/geo/buffer", params={"lat": 12.9352, "lon": 77.6245, "radius_km": 1.5})
    assert ok.status_code == 200
    assert ok.json()["all_businesses_in_radius"] > 0
    assert "utm43n" in ok.json()["distance_type"].lower()

    bad = client.get("/api/geo/buffer", params={"lat": 19.0760, "lon": 72.8777, "radius_km": 1.5})  # Mumbai
    assert bad.status_code == 400


def test_09_dataset_upload_validation_rejects_outside_bengaluru(admin_headers):
    csv_content = (
        "name,category,latitude,longitude\n"
        "Bengaluru Valid Test Mart,supermarket,12.9716,77.5946\n"
        "Indiranagar Valid Cafe,cafe,12.9784,77.6408\n"
        "Mumbai Rejected Store,supermarket,19.0760,72.8777\n"
        "London Rejected Shop,cafe,51.5072,-0.1276\n"
    ).encode("utf-8")

    # Preview-only validation check
    r = client.post(
        "/api/datasets/upload",
        headers=admin_headers,
        files={"file": ("test_validation.csv", io.BytesIO(csv_content), "text/csv")},
        data={
            "name": "Geo Validation Test Dataset",
            "category": "competitors",
            "data_classification": "USER-UPLOADED DATA",
            "source_name": "Pytest",
            "dataset_vintage": "2026",
            "preview_only": "true",
        },
    )
    assert r.status_code == 200, r.text
    vs = r.json()["validation_summary"]
    assert vs["total_rows"] == 4
    assert vs["valid_rows"] == 2
    assert vs["outside_bengaluru_rejected"] == 2


def test_10_scoring_recalculation_and_expansion_recommendations(admin_headers):
    r = client.post("/api/scoring/calculate", headers=admin_headers, json={"category_slug": "all_retail"})
    assert r.status_code == 200, r.text
    assert r.json()["scored_count"] == 198
    exp = client.get("/api/expansion/opportunities")
    assert exp.status_code == 200
    assert len(exp.json()["items"]) == 40


def test_11_site_comparison_persistence():
    nbhds = client.get("/api/geo/neighbourhoods", params={"limit": 5}).json()["items"]
    ids = [n["id"] for n in nbhds[:3]]
    r = client.post("/api/comparison", json={"title": "Pytest Bengaluru Shortlist", "location_ids": ids})
    assert r.status_code == 200, r.text
    cid = r.json()["id"]
    fetched = client.get(f"/api/comparison/{cid}")
    assert fetched.status_code == 200
    assert len(fetched.json()["sites"]) == 3


def test_12_ml_registry_honesty():
    res = client.get("/api/ml/models")
    assert res.status_code == 200
    models = {m["model_type"]: m for m in res.json()["models"]}
    assert models["KMeans"]["status"] == "active"
    assert models["DBSCAN"]["status"] == "active"
    # Supervised models must NOT claim fabricated accuracy without labelled sales outcomes
    assert models["RandomForest"]["status"] == "awaiting_training_labels"
    assert models["XGBoost"]["status"] == "awaiting_training_labels"


def test_13_report_generation_pdf_xlsx_csv(admin_headers):
    for fmt in ("pdf", "xlsx", "csv"):
        r = client.post("/api/reports/generate", headers=admin_headers, json={
            "report_type": "location_suitability", "export_format": fmt, "zone": "East Bengaluru"
        })
        assert r.status_code == 200, f"{fmt} failed: {r.text}"
        dl = client.get(r.json()["download_url"])
        assert dl.status_code == 200
        assert len(dl.content) > 200
