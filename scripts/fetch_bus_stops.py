import json
import requests

q = """[out:json][timeout:90];
(
  node["highway"="bus_stop"](12.830,77.458,13.146,77.788);
);
out body 5000;"""

endpoints = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]
for ep in endpoints:
    try:
        r = requests.post(ep, data={"data": q}, headers={"User-Agent": "SiteSphere-Bengaluru-GIS/1.0"}, timeout=90)
        if r.status_code == 200:
            data = r.json()
            els = [e for e in data.get("elements", []) if "lat" in e and "lon" in e]
            print(f"OK {ep}: fetched {len(els)} BMTC bus stops with lat/lon coords.", flush=True)
            with open("datasets/business_pois/osm_bus_stops.json", "w", encoding="utf-8") as f:
                json.dump({"elements": els}, f)
            break
        else:
            print(f"FAIL {ep}: {r.status_code}")
    except Exception as e:
        print(f"ERR {ep}: {e}")
