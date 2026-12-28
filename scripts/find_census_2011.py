"""Check available Census 2011 BBMP ward-level datasets from public open sources."""
import requests
import re

HEADERS = {"User-Agent": "SiteSphere-Bengaluru-GIS/1.0 (educational project)"}

# 1. Check OpenCity page with browser-like User-Agent (just checking public HTML link)
for url in [
    "https://api.github.com/repos/archit15singh/sim-bangalore/contents",
    "https://api.github.com/repos/pigshell/india-census-2011/contents",
    "https://en.wikipedia.org/api/rest_v1/page/html/List_of_wards_in_Bangalore_(2010%E2%80%932020)",
    "https://en.wikipedia.org/api/rest_v1/page/html/List_of_wards_in_Bangalore",
]:
    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        print(f"{r.status_code} {len(r.content):>8} {url}")
        if r.status_code == 200 and "wikipedia" in url:
            has_84 = "8,4" in r.text or "84,4" in r.text or "Population" in r.text
            print(f"   has_pop_indicators={has_84}, tables={r.text.count('<table')}")
    except Exception as e:
        print(f"ERR {url}: {e}")

# 2. Search GitHub repositories for BBMP census 2011 CSV
try:
    r = requests.get(
        "https://api.github.com/search/repositories?q=bbmp+census+2011&per_page=8",
        headers=HEADERS,
        timeout=15,
    )
    if r.status_code == 200:
        print("--- GitHub repos bbmp census 2011 ---")
        for item in r.json().get("items", []):
            print(f"  {item['full_name']} | {item.get('description') or ''}")
except Exception as e:
    print(f"ERR gh search: {e}")

# 3. Search GitHub code/repos for opencity bengaluru census csv
try:
    r = requests.get(
        "https://api.github.com/search/repositories?q=bengaluru+census+2011+ward&per_page=8",
        headers=HEADERS,
        timeout=15,
    )
    if r.status_code == 200:
        print("--- GitHub repos bengaluru census 2011 ward ---")
        for item in r.json().get("items", []):
            print(f"  {item['full_name']} | {item.get('description') or ''}")
except Exception as e:
    print(f"ERR gh search2: {e}")
