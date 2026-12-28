"""Fetch verified public Bengaluru geospatial and POI datasets into datasets/."""
import json
import os
import time
import requests

HEADERS = {"User-Agent": "SiteSphere-Bengaluru-GIS/1.0 (https://github.com/sitesphere-bengaluru)"}

# Bengaluru BBMP bounding box (south, west, north, east)
# Verified from DataMeet BBMP 243 wards extent + Electronic City south buffer
BBOX = "12.830,77.458,13.146,77.788"


def check_existing_geojson_totals():
    p198 = "datasets/boundaries/bbmp_198_datameet.geojson"
    with open(p198, encoding="utf-8") as f:
        d = json.load(f)
    pops = [feat["properties"].get("POP_TOTAL") or 0 for feat in d["features"]]
    areas = [feat["properties"].get("AREA_SQ_KM") or 0 for feat in d["features"]]
    print(f"BBMP 198 wards POP_TOTAL sum = {sum(pops):,.0f}, AREA_SQ_KM sum = {sum(areas):,.2f}")

    # Check openbangalore/bangalore repo and similar GitHub repos for Census 2011 ward CSVs
    repos = [
        "https://api.github.com/repos/openbangalore/bangalore/contents",
        "https://api.github.com/repos/03shraddha/blr-metro/contents",
    ]
    for url in repos:
        try:
            r = requests.get(url, headers=HEADERS, timeout=15)
            print(f"Repo {url} -> {r.status_code}")
            if r.status_code == 200:
                for item in r.json()[:40]:
                    print(f"  - {item.get('name')} ({item.get('type')}, {item.get('size')}b)")
        except Exception as e:
            print(f"  ERR: {e}")


def fetch_overpass(name: str, query: str, out_path: str):
    if os.path.exists(out_path) and os.path.getsize(out_path) > 1000:
        print(f"SKIP {name}: already exists ({os.path.getsize(out_path)} bytes)")
        return True
    endpoints = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
    ]
    for ep in endpoints:
        try:
            print(f"Fetching {name} from {ep} ...")
            r = requests.post(ep, data={"data": query}, headers=HEADERS, timeout=110)
            if r.status_code == 200:
                data = r.json()
                els = data.get("elements", [])
                with open(out_path, "w", encoding="utf-8") as f:
                    json.dump(data, f)
                print(f"OK {name}: {len(els)} elements -> {out_path} ({os.path.getsize(out_path):,} bytes)")
                return True
            else:
                print(f"  FAIL {ep} status={r.status_code}: {r.text[:180]}")
        except Exception as e:
            print(f"  ERR {ep}: {e}")
        time.sleep(2)
    return False


def main():
    os.makedirs("datasets/business_pois", exist_ok=True)
    os.makedirs("datasets/demographics", exist_ok=True)

    check_existing_geojson_totals()

    queries = {
        "retail_shops": f"""[out:json][timeout:90];
(
  node["shop"~"supermarket|convenience|grocery|department_store|mall|clothes|apparel|electronics|mobile_phone|chemist|bakery|books|shoes|jewelry|furniture|hardware|sports|cosmetics|optician"]({BBOX});
  way["shop"~"supermarket|mall|department_store|clothes|electronics"]({BBOX});
);
out center tags 6000;""",
        "food_health_finance": f"""[out:json][timeout:90];
(
  node["amenity"~"cafe|restaurant|fast_food|pharmacy|bank|atm|clinic|hospital"]({BBOX});
  node["leisure"="fitness_centre"]({BBOX});
  node["shop"="fitness"]({BBOX});
  way["amenity"~"hospital|marketplace"]({BBOX});
);
out center tags 6000;""",
        "education_offices_transit": f"""[out:json][timeout:90];
(
  node["amenity"~"school|college|university|bus_station|parking"]({BBOX});
  way["amenity"~"school|college|university|bus_station"]({BBOX});
  node["railway"~"station|subway_entrance"]({BBOX});
  node["station"="subway"]({BBOX});
  node["office"~"it|company|corporate|software|telecommunication"]({BBOX});
  way["office"~"it|company|corporate"]({BBOX});
  way["landuse"="commercial"]({BBOX});
);
out center tags 5000;""",
        "bus_stops": f"""[out:json][timeout:90];
(
  node["highway"="bus_stop"]({BBOX});
);
out tags 5000;""",
    }

    for name, q in queries.items():
        fetch_overpass(name, q, f"datasets/business_pois/osm_{name}.json")
        time.sleep(2)


if __name__ == "__main__":
    main()
