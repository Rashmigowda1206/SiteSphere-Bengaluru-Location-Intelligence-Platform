"""Authoritative Bengaluru geographical constants and strict spatial bounds.

Every map, dataset import, search result, competitor POI, and recommendation
in SiteSphere is validated against the Bengaluru metropolitan study area.
"""
from typing import Dict, List, Tuple

CITY_NAME = "Bengaluru"
STATE_NAME = "Karnataka"
COUNTRY_NAME = "India"
LOCATION_LABEL = "BENGALURU | KARNATAKA | INDIA"

DEFAULT_CENTER_LAT = 12.9716
DEFAULT_CENTER_LON = 77.5946
DEFAULT_ZOOM = 11

# Coordinate Reference Systems
CRS_WGS84 = "EPSG:4326"       # Web mapping storage & GeoJSON output
CRS_UTM43N = "EPSG:32643"     # Projected metric CRS for Bengaluru (distances, buffers, area in m / km2)

# Strict Bengaluru Metropolitan Study Area bounding box (BBMP + Electronic City / Outer Growth Belt)
# Verified against DataMeet BBMP 243-ward & 198-ward extents + BMRDA core urban agglomeration
BENGALURU_BBOX: Dict[str, float] = {
    "min_lat": 12.7800,
    "max_lat": 13.1900,
    "min_lon": 77.4100,
    "max_lon": 77.8400,
}

# Tight BBMP administrative envelope (used for boundary diagnostics)
BBMP_BBOX: Dict[str, float] = {
    "min_lat": 12.8300,
    "max_lat": 13.1460,
    "min_lon": 77.4580,
    "max_lon": 77.7880,
}

# Data provenance classifications (Prompt Section 20)
DATA_CLASSIFICATIONS = [
    "OFFICIAL DATA",
    "OPEN DATA",
    "THIRD-PARTY DATA",
    "USER-UPLOADED DATA",
    "ESTIMATED DATA",
    "SYNTHETIC DEMONSTRATION DATA",
]

# Default weighted suitability model (Prompt Section 11)
DEFAULT_SCORING_WEIGHTS: Dict[str, float] = {
    "population": 0.20,
    "purchasing_power": 0.20,
    "competition_opportunity": 0.15,
    "accessibility": 0.15,
    "commercial_activity": 0.10,
    "demand": 0.15,
    "network_expansion": 0.05,
}

SUITABILITY_CATEGORIES: List[Tuple[float, float, str, str]] = [
    (80.0, 100.0, "Excellent Opportunity", "#20A779"),
    (65.0, 79.99, "High Potential", "#3267DB"),
    (45.0, 64.99, "Moderate Potential", "#F2A541"),
    (0.0, 44.99, "Low Potential", "#E65B6A"),
]

# Canonical Bengaluru zone mapping by locality/assembly constituency keywords
ZONE_NAMES = [
    "Central Bengaluru",
    "East Bengaluru",
    "South Bengaluru",
    "North Bengaluru",
    "West Bengaluru",
]

# Curated list of prominent searchable Bengaluru localities & their zone assignments.
# Exact coordinates are resolved from OSM / GeoJSON ward centroids during ingestion
# (never used as fake business data — used strictly for search aliases & zone labeling).
LOCALITY_ZONE_KEYWORDS: Dict[str, List[str]] = {
    "Central Bengaluru": [
        "mg road", "brigade road", "commercial street", "church street", "cubbon park",
        "vasanth nagar", "shivajinagar", "majestic", "kr market", "shanthinagar",
        "ashok nagar", "sampangiramanagar", "gandhi nagar", "chickpet", "cottonpet",
        "ulsoor", "richmond town", "sadashivanagar", "langford", "benson town",
        "frazer town", "pulakeshinagar", "bharathinagar", "halasuru", "wilson garden",
        "sudham nagar", "chamarajpet", "austin town", "neelasandra", "doddakallasandra_x",
        "tasker town", "kalasipalya", "st marks", "lavelle", "cunningham",
    ],
    "East Bengaluru": [
        "indiranagar", "domlur", "koramangala", "hsr layout", "bellandur", "marathahalli",
        "whitefield", "brookefield", "mahadevapura", "sarjapur", "varthur", "hagadur",
        "hoodi", "garudacharpalya", "kr puram", "krishnarajapuram", "ramamurthy nagar",
        "cv raman nagar", "jeevanbheema nagar", "jogupalya", "ejipura", "madiwala",
        "bommanahalli", "kudlu", "haralur", "kasavanahalli", "panathur", "munnekollal",
        "kadubeesanahalli", "a narayanapura", "vijnanapura", "horamavu", "banaswadi",
        "kaggadasapura", "doddanekkundi", "kadugodi", "immadihalli", "devarabeesanahalli",
    ],
    "South Bengaluru": [
        "jayanagar", "jp nagar", "j p nagar", "banashankari", "btm layout", "btm",
        "basavanagudi", "electronic city", "bannerghatta", "padmanabhanagar", "kumaraswamy",
        "uttarahalli", "konanakunte", "yelachenahalli", "puttenahalli", "jaraganahalli",
        "gottigere", "hulimavu", "arekere", "begur", "singasandra", "hongasandra",
        "bilekahalli", "sarakki", "shakambari", "yadiyur", "byrasandra", "tilak nagar",
        "pattabhiram nagar", "hanumanth nagar", "girinagar", "kathriguppe", "chikkalasandra",
        "uttarahalli", "subramanyapura", "anjanapura", "hemmi", "doddakallasandra",
    ],
    "North Bengaluru": [
        "hebbal", "yelahanka", "thanisandra", "manyata", "nagawara", "jakkur", "hennur",
        "sahakar nagar", "vidyaranyapura", "byatarayanapura", "kodigehalli", "dasarahalli_n",
        "rt nagar", "r t nagar", "ganga nagar", "sanjay nagar", "mathikere", "jalahalli",
        "peenya_n", "kaval byrasandra", "devara jeevanahalli", "kushal nagar", "lingarajapuram",
        "kalyan nagar", "kammanahalli", "hrbr", "kacharakanahalli", "hbr layout", "geddalahalli",
        "kogilu", "attur", "kempegowda", "chowdeswari", "dodda bommasandra", "kuvempu",
        "bagalur", "kothanur", "bhoopasandra", "hebbala", "armugam", "manorayanapalya",
    ],
    "West Bengaluru": [
        "rajajinagar", "malleshwaram", "malleswaram", "vijayanagar", "nagarbhavi",
        "yeshwanthpur", "yeshwanthpura", "basaveshwaranagar", "mahalakshmi", "nandini layout",
        "peenya", "laggere", "hegganahalli", "sunkadakatte", "kamakshipalya", "kengeri",
        "rajarajeshwari", "rr nagar", "nayandahalli", "deepanjali", "attiguppe", "hampi nagar",
        "chandra layout", "moodalapalya", "govindaraja", "marenahalli_w", "sriramamandir",
        "prakash nagar", "gayathri nagar", "subramanya nagar", "okhalipuram", "magadi road",
        "agrahara dasarahalli", "ullal", "jnanabharathi", "herohalli", "t dasarahalli",
        "bagalakunte", "chokkasandra", "mallasandra", "shettyhalli", "kottegepalya",
        "hosahalli", "bapuji", "gali anjaneya", "kempapura agrahara", "vrushabhavathi",
        "kamalanagar", "kaveripura",
    ],
}

# Verified major Bengaluru commercial hubs / localities to ensure searchable index
# (exact coordinates verified inside Bengaluru BBOX; enriched with OSM POIs & ward joins)
FEATURED_LOCALITIES = [
    # Central Bengaluru
    ("MG Road", "Central Bengaluru", 12.9756, 77.6066),
    ("Brigade Road", "Central Bengaluru", 12.9718, 77.6070),
    ("Commercial Street", "Central Bengaluru", 12.9822, 77.6083),
    ("Church Street", "Central Bengaluru", 12.9750, 77.6048),
    ("Cubbon Park", "Central Bengaluru", 12.9763, 77.5929),
    ("Vasanth Nagar", "Central Bengaluru", 12.9901, 77.5906),
    ("Shivajinagar", "Central Bengaluru", 12.9857, 77.6057),
    ("Majestic", "Central Bengaluru", 12.9767, 77.5713),
    ("KR Market", "Central Bengaluru", 12.9634, 77.5775),
    # East Bengaluru
    ("Indiranagar", "East Bengaluru", 12.9784, 77.6408),
    ("Domlur", "East Bengaluru", 12.9609, 77.6387),
    ("Koramangala", "East Bengaluru", 12.9352, 77.6245),
    ("HSR Layout", "East Bengaluru", 12.9121, 77.6446),
    ("Bellandur", "East Bengaluru", 12.9260, 77.6762),
    ("Marathahalli", "East Bengaluru", 12.9591, 77.6974),
    ("Whitefield", "East Bengaluru", 12.9698, 77.7500),
    ("Brookefield", "East Bengaluru", 12.9675, 77.7176),
    ("Mahadevapura", "East Bengaluru", 12.9877, 77.6850),
    ("Sarjapur Road", "East Bengaluru", 12.9081, 77.6855),
    # South Bengaluru
    ("Jayanagar", "South Bengaluru", 12.9250, 77.5938),
    ("JP Nagar", "South Bengaluru", 12.9063, 77.5857),
    ("Banashankari", "South Bengaluru", 12.9255, 77.5468),
    ("BTM Layout", "South Bengaluru", 12.9166, 77.6101),
    ("Basavanagudi", "South Bengaluru", 12.9406, 77.5738),
    ("Electronic City", "South Bengaluru", 12.8399, 77.6770),
    ("Bannerghatta Road", "South Bengaluru", 12.8895, 77.5970),
    # North Bengaluru
    ("Hebbal", "North Bengaluru", 13.0358, 77.5970),
    ("Yelahanka", "North Bengaluru", 13.1007, 77.5963),
    ("Thanisandra", "North Bengaluru", 13.0596, 77.6322),
    ("Manyata Tech Park", "North Bengaluru", 13.0457, 77.6203),
    ("Nagawara", "North Bengaluru", 13.0419, 77.6238),
    ("Jakkur", "North Bengaluru", 13.0764, 77.6030),
    ("Hennur", "North Bengaluru", 13.0285, 77.6365),
    # West Bengaluru
    ("Rajajinagar", "West Bengaluru", 12.9982, 77.5530),
    ("Malleshwaram", "West Bengaluru", 13.0031, 77.5643),
    ("Vijayanagar", "West Bengaluru", 12.9719, 77.5301),
    ("Vijayanagar Extension", "West Bengaluru", 12.9610, 77.5230),
    ("Nagarbhavi", "West Bengaluru", 12.9592, 77.5091),
    ("Yeshwanthpur", "West Bengaluru", 13.0238, 77.5529),
]


def is_within_bengaluru(lat: float, lon: float, strict_bbmp: bool = False) -> bool:
    """Return True if WGS84 (lat, lon) lies inside the Bengaluru study envelope."""
    if lat is None or lon is None:
        return False
    b = BBMP_BBOX if strict_bbmp else BENGALURU_BBOX
    return (b["min_lat"] <= float(lat) <= b["max_lat"]) and (b["min_lon"] <= float(lon) <= b["max_lon"])


def classify_suitability(score: float) -> Tuple[str, str]:
    for lo, hi, label, color in SUITABILITY_CATEGORIES:
        if lo <= score <= hi:
            return label, color
    if score > 100:
        return "Excellent Opportunity", "#20A779"
    return "Low Potential", "#E65B6A"


def infer_zone(name: str, lat: float, lon: float) -> str:
    """Assign one of the five Bengaluru zones using keyword matching then spatial bearing from MG Road / City Center."""
    low = (name or "").lower()
    for zone, kws in LOCALITY_ZONE_KEYWORDS.items():
        if any(kw in low for kw in kws):
            return zone
    # Fallback: spatial bearing from Bengaluru city center (12.9716, 77.5946)
    dlat = lat - DEFAULT_CENTER_LAT
    dlon = lon - DEFAULT_CENTER_LON
    # Central radius ~3.5 km
    if (dlat * 111.0) ** 2 + (dlon * 108.0) ** 2 <= 3.5 ** 2:
        return "Central Bengaluru"
    if abs(dlat) >= abs(dlon):
        return "North Bengaluru" if dlat > 0 else "South Bengaluru"
    return "East Bengaluru" if dlon > 0 else "West Bengaluru"
