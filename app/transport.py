<<<<<<< HEAD
"""Configurable academic route optimisation across Maharashtra for LifeLink-AI."""
=======
"""LifeLink-AI academic transport optimisation.

The module supports two layers:
1. A deterministic A* travel-time graph that works offline.
2. Optional OpenStreetMap/OSRM road routing when ENABLE_LIVE_ROUTING=1.

The online layer is best-effort and automatically falls back to A* if unavailable.
No live traffic or medical preservation limit is claimed.
"""
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
import heapq, math, os, json
from urllib.parse import quote_plus
from urllib.request import Request, urlopen
from datetime import datetime, timedelta

<<<<<<< HEAD
MAHARASHTRA_DISTRICTS = [
    'Ahmednagar', 'Akola', 'Amravati', 'Beed', 'Bhandara', 'Buldhana',
    'Chandrapur', 'Chhatrapati Sambhajinagar', 'Dharashiv', 'Dhule',
    'Gadchiroli', 'Gondia', 'Hingoli', 'Jalgaon', 'Jalna', 'Kolhapur',
    'Latur', 'Mumbai', 'Nagpur', 'Nanded', 'Nandurbar', 'Nashik',
    'Navi Mumbai', 'Palghar', 'Parbhani', 'Pune', 'Raigad', 'Ratnagiri',
    'Sangli', 'Satara', 'Sindhudurg', 'Solapur', 'Thane', 'Wardha',
    'Washim', 'Yavatmal'
]

CITY_COORDS = {
    'Pune': (18.5204, 73.8567),
    'Nashik': (20.0059, 73.7797),
    'Mumbai': (19.0760, 72.8777),
    'Ahmednagar': (19.0948, 74.7480),
    'Thane': (19.2183, 72.9781),
    'Navi Mumbai': (19.0330, 73.0297),
    'Palghar': (19.6936, 72.7655),
    'Raigad': (18.5158, 73.1822),
    'Satara': (17.6805, 74.0183),
    'Sangli': (16.8524, 74.5815),
    'Kolhapur': (16.7050, 74.2433),
    'Solapur': (17.6599, 75.9064),
    'Dhule': (20.9042, 74.7749),
    'Nandurbar': (21.3683, 74.2384),
    'Jalgaon': (21.0077, 75.5626),
    'Chhatrapati Sambhajinagar': (19.8762, 75.3433),
    'Jalna': (19.8347, 75.8816),
    'Beed': (18.9891, 75.7601),
    'Dharashiv': (18.1856, 76.0419),
    'Latur': (18.4088, 76.5604),
    'Parbhani': (19.2686, 76.7738),
    'Hingoli': (19.7196, 77.1472),
    'Nanded': (19.1383, 77.3210),
    'Buldhana': (20.5292, 76.1843),
    'Akola': (20.7002, 77.0082),
    'Washim': (20.1110, 77.1357),
    'Amravati': (20.9320, 77.7523),
    'Yavatmal': (20.3888, 78.1204),
    'Wardha': (20.7453, 78.6022),
    'Nagpur': (21.1458, 79.0882),
    'Bhandara': (21.1714, 79.6548),
    'Gondia': (21.4624, 80.1961),
    'Chandrapur': (19.9615, 79.2961),
    'Gadchiroli': (20.1809, 80.0035),
    'Ratnagiri': (16.9902, 73.3120),
    'Sindhudurg': (16.1215, 73.6933)
}

LOCATION_ALIASES = {
    'aurangabad': 'Chhatrapati Sambhajinagar',
    'sambhajinagar': 'Chhatrapati Sambhajinagar',
    'osmanabad': 'Dharashiv',
    'alibag': 'Raigad',
    'sanjivani medical center': 'Pune',
    'pune heart institute': 'Pune',
    'nashik civil hospital': 'Nashik',
    'ahmednagar hospital': 'Ahmednagar',
    'mumbai hospital': 'Mumbai',
    'kem hospital': 'Mumbai',
    'lilavati hospital': 'Mumbai',
    'tata memorial': 'Mumbai',
    'ruby hall': 'Pune',
    'deenanath mangeshkar': 'Pune',
    'aiims nagpur': 'Nagpur',
    'government medical college nagpur': 'Nagpur',
    'chhatrapati shahu hospital': 'Kolhapur',
    'sahyadri hospital': 'Pune',
    'ruby hall clinic': 'Pune',
    'mgm hospital': 'Chhatrapati Sambhajinagar',
    'apollo hospital nashik': 'Nashik',
}

_DISTRICT_HOSPITAL_NAMES = {
    'Ahmednagar': 'Vikhe Patil Memorial Hospital, Ahmednagar',
    'Akola': 'Government Medical College & Hospital, Akola',
    'Amravati': 'PDMMC Super Specialty Hospital, Amravati',
    'Beed': 'Swami Ramanand Teerth Hospital, Beed',
    'Bhandara': 'District General & Organ Center, Bhandara',
    'Buldhana': 'Civil Hospital & Transplant Unit, Buldhana',
    'Chandrapur': 'GMC & Regional Transplant Center, Chandrapur',
    'Chhatrapati Sambhajinagar': 'MGM Medical College & Hospital, Chhatrapati Sambhajinagar',
    'Dharashiv': 'District Civil & Kidney Care Hospital, Dharashiv',
    'Dhule': 'SBH Government Medical College, Dhule',
    'Gadchiroli': 'District Hospital & Trauma Center, Gadchiroli',
    'Gondia': 'KGMC General Hospital, Gondia',
    'Hingoli': 'District Civil Hospital, Hingoli',
    'Jalgaon': 'Ulhas Patil Medical College & Hospital, Jalgaon',
    'Jalna': 'Deepak Hospital & Nephrology Center, Jalna',
    'Kolhapur': 'CPR Government Medical College, Kolhapur',
    'Latur': 'Vilasrao Deshmukh GMC Hospital, Latur',
    'Mumbai': 'KEM Organ Transplant Institute, Mumbai',
    'Nagpur': 'GMC & Super Specialty Hospital, Nagpur',
    'Nanded': 'Dr. Shankarrao Chavan GMC, Nanded',
    'Nandurbar': 'District General Hospital, Nandurbar',
    'Nashik': 'Apollo Specialty Hospital, Nashik',
    'Navi Mumbai': 'Apollo Hospitals, Navi Mumbai',
    'Palghar': 'Rural & Sub-District Transplant Hub, Palghar',
    'Parbhani': 'District Hospital & Dialysis Center, Parbhani',
    'Pune': 'Sahyadri Transplant Center, Pune',
    'Raigad': 'District Civil Hospital, Raigad',
    'Ratnagiri': 'District General Hospital, Ratnagiri',
    'Sangli': 'Bharati Vidyapeeth Medical Hospital, Sangli',
    'Satara': 'Krishna Institute of Medical Sciences, Satara',
    'Sindhudurg': 'SSP Medical College & Hospital, Sindhudurg',
    'Solapur': 'Dr. Vaishampayan Memorial GMC, Solapur',
    'Thane': 'Jupiter Lifeline Hospital, Thane',
    'Wardha': 'Acharya Vinoba Bhave Rural Hospital, Wardha',
    'Washim': 'District Civil & Transplant Unit, Washim',
    'Yavatmal': 'Shri Vasantrao Naik GMC, Yavatmal',
}

_PRESET_HOSPITAL_EMAILS = {
    'Pune': 'hospital@lifelink.ai',
    'Mumbai': 'kem.mumbai@lifelink.ai',
    'Nashik': 'apollo.nashik@lifelink.ai',
    'Nagpur': 'gmc.nagpur@lifelink.ai',
}

_PRESET_HOSPITAL_COORDS = {
    'Pune': (18.5108, 73.8330, 'Plot 30-C, Erandwane, Karve Road, Pune, Maharashtra 411004'),
    'Mumbai': (19.0022, 72.8421, 'Acharya Donde Marg, Parel East, Mumbai, Maharashtra 400012'),
    'Nashik': (20.0112, 73.8055, 'Swaminarayan Nagar, Panchavati, Nashik, Maharashtra 422003'),
    'Nagpur': (21.1257, 79.0924, 'Hanuman Nagar, Ajni Road, Nagpur, Maharashtra 440003'),
}

SEEDED_HOSPITAL_DIRECTORY = []
for _dist in MAHARASHTRA_DISTRICTS:
    _slug = _dist.lower().replace(' ', '.')
    _lat, _lon = CITY_COORDS[_dist]
    _addr = f"Organ Transplant & Surgical Wing, {_dist}, Maharashtra"
    if _dist in _PRESET_HOSPITAL_COORDS:
        _lat, _lon, _addr = _PRESET_HOSPITAL_COORDS[_dist]
    SEEDED_HOSPITAL_DIRECTORY.append({
        'name': _DISTRICT_HOSPITAL_NAMES[_dist],
        'email': _PRESET_HOSPITAL_EMAILS.get(_dist, f"hospital.{_slug}@lifelink.ai"),
        'city': _dist,
        'address': _addr,
        'latitude': _lat,
        'longitude': _lon,
    })

# Configured academic road network across Maharashtra
RAW_CONNECTIONS = [
    # Core baseline edges (exact parameters calibrated for academic test cases)
    ('Pune', 'Nashik', 170.0, 80.0, 1.00),
    ('Pune', 'Mumbai', 150.0, 45.0, 1.80),
    ('Pune', 'Ahmednagar', 120.0, 60.0, 1.15),
    ('Nashik', 'Ahmednagar', 90.0, 65.0, 1.05),
    ('Nashik', 'Mumbai', 210.0, 80.0, 1.00),
    ('Ahmednagar', 'Mumbai', 260.0, 60.0, 1.25),

    # Mumbai Metropolitan, Konkan & Western Highway
    ('Mumbai', 'Thane', 35.0, 45.0, 1.80),
    ('Mumbai', 'Navi Mumbai', 30.0, 50.0, 1.50),
    ('Mumbai', 'Raigad', 80.0, 55.0, 1.40),
    ('Thane', 'Palghar', 75.0, 65.0, 1.00),
    ('Thane', 'Nashik', 140.0, 70.0, 1.05),
    ('Palghar', 'Nashik', 155.0, 60.0, 1.00),
    ('Navi Mumbai', 'Raigad', 65.0, 65.0, 1.00),
    ('Raigad', 'Ratnagiri', 210.0, 60.0, 1.00),
    ('Ratnagiri', 'Sindhudurg', 130.0, 60.0, 1.00),
    ('Ratnagiri', 'Kolhapur', 130.0, 55.0, 1.00),
    ('Ratnagiri', 'Satara', 180.0, 55.0, 1.00),
    ('Sindhudurg', 'Kolhapur', 110.0, 55.0, 1.00),

    # Southern & Western Maharashtra
    ('Pune', 'Satara', 110.0, 80.0, 1.00),
    ('Pune', 'Solapur', 250.0, 80.0, 1.00),
    ('Satara', 'Kolhapur', 120.0, 80.0, 1.00),
    ('Satara', 'Sangli', 125.0, 70.0, 1.00),
    ('Satara', 'Solapur', 220.0, 70.0, 1.00),
    ('Kolhapur', 'Sangli', 50.0, 70.0, 1.00),
    ('Sangli', 'Solapur', 180.0, 75.0, 1.00),
    ('Solapur', 'Ahmednagar', 225.0, 70.0, 1.00),
    ('Solapur', 'Dharashiv', 68.0, 75.0, 1.00),
    ('Solapur', 'Latur', 120.0, 70.0, 1.00),

    # North Maharashtra (Khandesh)
    ('Ahmednagar', 'Chhatrapati Sambhajinagar', 110.0, 75.0, 1.00),
    ('Ahmednagar', 'Beed', 135.0, 70.0, 1.00),
    ('Nashik', 'Dhule', 160.0, 80.0, 1.00),
    ('Nashik', 'Jalgaon', 230.0, 75.0, 1.00),
    ('Nashik', 'Chhatrapati Sambhajinagar', 180.0, 75.0, 1.00),
    ('Dhule', 'Nandurbar', 90.0, 70.0, 1.00),
    ('Dhule', 'Jalgaon', 90.0, 80.0, 1.00),
    ('Dhule', 'Chhatrapati Sambhajinagar', 150.0, 70.0, 1.00),
    ('Jalgaon', 'Buldhana', 130.0, 70.0, 1.00),
    ('Jalgaon', 'Chhatrapati Sambhajinagar', 155.0, 70.0, 1.00),

    # Marathwada
    ('Chhatrapati Sambhajinagar', 'Jalna', 60.0, 80.0, 1.00),
    ('Chhatrapati Sambhajinagar', 'Beed', 125.0, 70.0, 1.00),
    ('Jalna', 'Buldhana', 110.0, 70.0, 1.00),
    ('Jalna', 'Parbhani', 110.0, 70.0, 1.00),
    ('Jalna', 'Beed', 100.0, 70.0, 1.00),
    ('Beed', 'Dharashiv', 105.0, 70.0, 1.00),
    ('Beed', 'Latur', 130.0, 70.0, 1.00),
    ('Beed', 'Parbhani', 135.0, 70.0, 1.00),
    ('Dharashiv', 'Latur', 70.0, 75.0, 1.00),
    ('Latur', 'Nanded', 130.0, 70.0, 1.00),
    ('Latur', 'Parbhani', 120.0, 70.0, 1.00),
    ('Parbhani', 'Nanded', 70.0, 75.0, 1.00),
    ('Parbhani', 'Hingoli', 75.0, 70.0, 1.00),
    ('Hingoli', 'Nanded', 80.0, 70.0, 1.00),
    ('Hingoli', 'Washim', 80.0, 70.0, 1.00),
    ('Nanded', 'Yavatmal', 170.0, 70.0, 1.00),

    # Vidarbha
    ('Buldhana', 'Akola', 100.0, 75.0, 1.00),
    ('Buldhana', 'Washim', 120.0, 70.0, 1.00),
    ('Akola', 'Washim', 80.0, 75.0, 1.00),
    ('Akola', 'Amravati', 100.0, 80.0, 1.00),
    ('Washim', 'Amravati', 130.0, 70.0, 1.00),
    ('Washim', 'Yavatmal', 110.0, 70.0, 1.00),
    ('Amravati', 'Wardha', 110.0, 80.0, 1.00),
    ('Amravati', 'Yavatmal', 95.0, 70.0, 1.00),
    ('Amravati', 'Nagpur', 155.0, 85.0, 1.00),
    ('Yavatmal', 'Wardha', 75.0, 75.0, 1.00),
    ('Yavatmal', 'Chandrapur', 145.0, 70.0, 1.00),
    ('Wardha', 'Nagpur', 75.0, 85.0, 1.00),
    ('Wardha', 'Chandrapur', 130.0, 70.0, 1.00),
    ('Nagpur', 'Bhandara', 65.0, 80.0, 1.00),
    ('Nagpur', 'Chandrapur', 150.0, 75.0, 1.00),
    ('Nagpur', 'Gondia', 160.0, 75.0, 1.00),
    ('Bhandara', 'Gondia', 95.0, 75.0, 1.00),
    ('Bhandara', 'Chandrapur', 160.0, 70.0, 1.00),
    ('Gondia', 'Gadchiroli', 180.0, 65.0, 1.00),
    ('Chandrapur', 'Gadchiroli', 80.0, 70.0, 1.00)
]

EDGES = {c: {} for c in CITY_COORDS}
for u, v, km, sp, tf in RAW_CONNECTIONS:
    if u in EDGES and v in EDGES:
        EDGES[u][v] = (float(km), float(sp), float(tf))
        EDGES[v][u] = (float(km), float(sp), float(tf))

TRAFFIC_FACTORS = {'LOW': 1.0, 'MEDIUM': 1.25, 'HIGH': 1.50, 'VERY_HIGH': 1.80}
# Real-time organ preservation limits (overall survival range: 4 to 36 hours)
ORGAN_SURVIVAL_WINDOWS = {
    'Heart': {'min_hours': 4.0, 'max_hours': 6.0, 'optimal_minutes': 240, 'max_minutes': 360},
    'Kidney': {'min_hours': 24.0, 'max_hours': 36.0, 'optimal_minutes': 1440, 'max_minutes': 2160},
    'Lung': {'min_hours': 4.0, 'max_hours': 6.0, 'optimal_minutes': 240, 'max_minutes': 360},
    'Liver': {'min_hours': 8.0, 'max_hours': 12.0, 'optimal_minutes': 480, 'max_minutes': 720},
    'Pancreas': {'min_hours': 12.0, 'max_hours': 18.0, 'optimal_minutes': 720, 'max_minutes': 1080},
}
ORGAN_MAX_MINUTES = {k: v['max_minutes'] for k, v in ORGAN_SURVIVAL_WINDOWS.items()}


def normalise_traffic(value):
    if isinstance(value, (int, float)):
        return max(0.1, float(value))
    return TRAFFIC_FACTORS.get(str(value or 'LOW').upper(), 1.0)


def edge_time_hours(distance, speed, traffic_factor):
    return (distance / max(speed, 1.0)) * normalise_traffic(traffic_factor)


def city(location):
    text = (location or '').strip().lower()
    if not text:
        return None
    for alias, name in LOCATION_ALIASES.items():
        if alias in text:
            return name
    for name in CITY_COORDS:
        if name.lower() == text:
            return name
    for name in CITY_COORDS:
        if name.lower() in text:
            return name
    return None


def geocode_location(location):
    """Optional Nominatim geocoding; snaps to nearest Maharashtra district node."""
    known = city(location)
    if known:
        coords = CITY_COORDS[known]
        return {'query': location, 'city': known, 'coordinates': coords, 'lat': coords[0], 'lon': coords[1], 'source': 'configured city/alias'}
    if os.getenv('ENABLE_GEOCODING', '0') != '1':
        return None
    try:
        req = Request(
            'https://nominatim.openstreetmap.org/search?format=json&limit=1&q=' + quote_plus(location),
            headers={'User-Agent': 'LifeLink-AI-BTech-Academic/1.0'}
        )
        with urlopen(req, timeout=5) as response:
            data = json.loads(response.read().decode('utf-8'))
        if not data:
            return None
        lat, lon = float(data[0]['lat']), float(data[0]['lon'])
        nearest = min(CITY_COORDS, key=lambda n: math.hypot(CITY_COORDS[n][0] - lat, CITY_COORDS[n][1] - lon))
        return {'query': location, 'city': nearest, 'coordinates': (lat, lon), 'lat': lat, 'lon': lon, 'source': 'Nominatim; snapped to configured academic graph'}
=======
CITY_COORDS = {
    'Pune': (18.5204,73.8567), 'Nashik': (20.0059,73.7797),
    'Mumbai': (19.0760,72.8777), 'Ahmednagar': (19.0948,74.7480),
    'Sinnar': (19.8450,73.9980), 'Shirdi': (19.7667,74.4770),
    'Thane': (19.2183,72.9781)
}
LOCATION_ALIASES = {
 'sanjivani medical center':'Pune', 'pune heart institute':'Pune',
 'nashik civil hospital':'Nashik', 'ahmednagar hospital':'Ahmednagar',
 'mumbai hospital':'Mumbai', 'sanjivani hospital':'Pune',
 'sinnar hospital':'Sinnar', 'shirdi hospital':'Shirdi', 'thane hospital':'Thane'
}
# distance_km, nominal_speed_kmph, base_traffic_multiplier
EDGES = {
 'Pune': {'Nashik': (170,80,1.00), 'Mumbai': (150,45,1.80), 'Ahmednagar': (120,60,1.15)},
 'Nashik': {'Pune': (170,80,1.00), 'Ahmednagar': (90,65,1.05), 'Mumbai': (210,80,1.00), 'Sinnar': (30,65,1.00), 'Shirdi': (90,70,1.00)},
 'Ahmednagar': {'Pune': (120,60,1.15), 'Nashik': (90,65,1.05), 'Mumbai': (260,60,1.25), 'Shirdi': (90,65,1.00)},
 'Mumbai': {'Pune': (150,45,1.80), 'Nashik': (210,80,1.00), 'Ahmednagar': (260,60,1.25), 'Thane': (35,55,1.10)},
 'Sinnar': {'Nashik': (30,65,1.00), 'Shirdi': (75,70,1.00), 'Ahmednagar': (105,65,1.00)},
 'Shirdi': {'Sinnar': (75,70,1.00), 'Ahmednagar': (90,65,1.00), 'Nashik': (90,70,1.00)},
 'Thane': {'Mumbai': (35,55,1.10)}
}
TRAFFIC_FACTORS={'LOW':1.0,'MEDIUM':1.25,'HIGH':1.50,'VERY_HIGH':1.80}
ORGAN_MAX_MINUTES={'Kidney':180,'Liver':360,'Heart':240,'Lung':240,'Pancreas':360}


def normalise_traffic(value):
    if isinstance(value,(int,float)): return max(0.1,float(value))
    return TRAFFIC_FACTORS.get(str(value or 'LOW').upper(),1.0)


def edge_time_hours(distance,speed,traffic_factor):
    return (distance/max(speed,1.0))*normalise_traffic(traffic_factor)


def city(location):
    text=(location or '').strip().lower()
    if not text: return None
    for alias,name in LOCATION_ALIASES.items():
        if alias in text: return name
    return next((n for n in CITY_COORDS if n.lower() in text),None)


def geocode_location(location):
    known=city(location)
    if known:
        return {'query':location,'city':known,'coordinates':CITY_COORDS[known],'source':'configured city/alias'}
    if os.getenv('ENABLE_GEOCODING','0')!='1': return None
    try:
        req=Request('https://nominatim.openstreetmap.org/search?format=json&limit=1&q='+quote_plus(location),headers={'User-Agent':'LifeLink-AI-BTech-Academic/1.0'})
        with urlopen(req,timeout=5) as response: data=json.loads(response.read().decode('utf-8'))
        if not data: return None
        lat,lon=float(data[0]['lat']),float(data[0]['lon'])
        nearest=min(CITY_COORDS,key=lambda n: math.hypot(CITY_COORDS[n][0]-lat,CITY_COORDS[n][1]-lon))
        return {'query':location,'city':nearest,'coordinates':(lat,lon),'source':'Nominatim; snapped to configured academic graph'}
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
    except Exception:
        return None


<<<<<<< HEAD
def _heuristic(node, destination):
    if node not in CITY_COORDS or destination not in CITY_COORDS:
        return 0.0
    a, b = CITY_COORDS[node], CITY_COORDS[destination]
    dx = (a[0] - b[0]) * 111.0
    dy = (a[1] - b[1]) * 104.0
    return math.hypot(dx, dy) / 90.0


def _path_cost(path, overrides=None):
    distance = hours = 0.0
    overrides = overrides or {}
    for a, b in zip(path, path[1:]):
        if a not in EDGES or b not in EDGES[a]:
            continue
        km, speed, factor = EDGES[a][b]
        f = normalise_traffic(overrides.get(f'{a}->{b}', factor))
        distance += km
        hours += edge_time_hours(km, speed, f)
    return distance, hours


def _dijkstra(src, dst, overrides=None, excluded_edges=None):
    excluded = excluded_edges or set()
    overrides = overrides or {}
    queue = [(0.0, src, [src], 0.0)]
    visited = {}
    while queue:
        cost, u, path, dist = heapq.heappop(queue)
        if u in visited and visited[u] <= cost:
            continue
        visited[u] = cost
        if u == dst:
            return {
                'nodes': path,
                'travel_hours': round(cost, 3),
                'distance_km': round(dist, 2)
            }
        for v, (km, sp, tf) in EDGES.get(u, {}).items():
            if (u, v) in excluded or (v, u) in excluded:
                continue
            f = normalise_traffic(overrides.get(f'{u}->{v}', tf))
            step = edge_time_hours(km, sp, f)
            heapq.heappush(queue, (cost + step, v, path + [v], dist + km))
    return None


def alternative_routes(src, dst, overrides=None):
    """Calculates all distinct candidate paths including direct edge, midpoints, and detours."""
    candidates = []
    if dst in EDGES.get(src, {}):
        candidates.append([src, dst])
    for mid in EDGES.get(src, {}):
        if mid not in (src, dst) and dst in EDGES.get(mid, {}):
            candidates.append([src, mid, dst])

    # Also add shortest path via dijkstra if not present
    p_opt = _dijkstra(src, dst, overrides)
    if p_opt and p_opt['nodes'] not in candidates:
        candidates.append(p_opt['nodes'])

    # Alternative multi-hop paths via hubs
    hubs = ['Pune', 'Nashik', 'Ahmednagar', 'Chhatrapati Sambhajinagar', 'Amravati', 'Nagpur', 'Kolhapur', 'Thane']
    for hub in hubs:
        if hub not in (src, dst):
            p1 = _dijkstra(src, hub, overrides)
            p2 = _dijkstra(hub, dst, overrides)
            if p1 and p2:
                merged = p1['nodes'][:-1] + p2['nodes']
                if len(merged) == len(set(merged)):
                    candidates.append(merged)

    rows = []
    seen = set()
    for path in candidates:
        key = tuple(path)
        if key in seen:
            continue
        seen.add(key)
        distance, hours = _path_cost(path, overrides)
        coords = [list(CITY_COORDS[n]) for n in path if n in CITY_COORDS]
        mins = int(round(hours * 60))
        formatted = f"{mins // 60} hr {mins % 60} min" if mins >= 60 else f"{mins} min"
        rows.append({
            'nodes': path,
            'distance_km': round(distance, 2),
            'travel_hours': round(hours, 3),
            'eta_formatted': formatted,
            'coordinates': coords
        })

    # Sort strictly by travel_hours ascending
    rows.sort(key=lambda x: x['travel_hours'])
    types = ['Shortest / Fastest Route', 'Medium / Highway Alternative', 'Alternative / Detour Route']
    for idx, r in enumerate(rows, 1):
        r['rank'] = idx
        r['route_type'] = types[min(idx - 1, len(types) - 1)]

    return rows


def find_fastest_route(source, destination, traffic_overrides=None):
    """Calculates lowest travel-time route on the Maharashtra road graph with multi-route options."""
    src_info = geocode_location(source)
    dst_info = geocode_location(destination)
    src = src_info['city'] if src_info else None
    dst = dst_info['city'] if dst_info else None
    if not src or not dst:
        raise ValueError('Both pickup and destination must contain a supported Maharashtra district (e.g. Pune, Nashik, Mumbai, Ahmednagar, Nagpur).')

    if src == dst:
        return {
            'source': src,
            'destination': dst,
            'distance_km': 0.0,
            'travel_hours': 0.0,
            'nodes': [src],
            'algorithm': 'A* (travel-time weighted)',
            'coordinates': [list(CITY_COORDS[src])] if src in CITY_COORDS else [],
            'eta_formatted': '0 min',
            'alternatives': [],
            'routes': []
        }

    overrides = traffic_overrides or {}
    queue = [(_heuristic(src, dst), 0.0, src, [src], 0.0)]
    best = {}
    optimal_path = None
    min_dist = 0.0

    while queue:
        _, cost, node, path, distance = heapq.heappop(queue)
        if node in best and best[node] <= cost:
            continue
        best[node] = cost
        if node == dst:
            optimal_path = path
            min_dist = distance
            cost_val = cost
            break
        for nxt, (km, speed, factor) in EDGES.get(node, {}).items():
            f = normalise_traffic(overrides.get(f'{node}->{nxt}', factor))
            step = edge_time_hours(km, speed, f)
            heapq.heappush(queue, (cost + step + _heuristic(nxt, dst), cost + step, nxt, path + [nxt], distance + km))

    if not optimal_path:
        raise ValueError('No route exists in the configured transport graph.')

    all_alts = alternative_routes(src, dst, overrides)
    mins = int(round(cost_val * 60))
    eta_text = f"{mins // 60} hr {mins % 60} min" if mins >= 60 else f"{mins} min"
    coords = [list(CITY_COORDS[n]) for n in optimal_path if n in CITY_COORDS]

    return {
        'source': src,
        'destination': dst,
        'distance_km': round(min_dist, 2),
        'travel_hours': round(cost_val, 3),
        'nodes': optimal_path,
        'algorithm': 'A* (travel-time weighted)',
        'coordinates': coords,
        'eta_formatted': eta_text,
        'alternatives': all_alts,
        'routes': all_alts[:3]
    }


def calculate_eta(travel_hours, departure=None):
    return (departure or datetime.utcnow()) + timedelta(hours=float(travel_hours))


def get_organ_survival_window(organ):
    key = str(organ or 'Kidney').strip().title()
    return key, ORGAN_SURVIVAL_WINDOWS.get(
        key,
        {'min_hours': 4.0, 'max_hours': 36.0, 'optimal_minutes': 240, 'max_minutes': 2160},
    )


def check_transport_feasibility(organ, travel_hours, harvest_hours=0):
    organ_key, win = get_organ_survival_window(organ)
    maximum = win['max_minutes']
    optimal_max = win['optimal_minutes']
    elapsed = max(0.0, float(harvest_hours or 0)) * 60
    estimated = float(travel_hours) * 60
    total_minutes = elapsed + estimated
    available = max(0.0, maximum - elapsed)
    remaining = round(available - estimated, 1)
    feasible = total_minutes <= maximum
    within_optimal = total_minutes <= optimal_max
    total_hours = round(total_minutes / 60.0, 2)
    remaining_hours = round(remaining / 60.0, 2)

    if not feasible:
        status_tier = 'EXCEEDED'
        label = f'EXCEEDED ({total_hours:.2f} hr > {win["max_hours"]:.0f} hr max for {organ_key})'
    elif within_optimal:
        status_tier = 'FEASIBLE'
        label = f'FEASIBLE ({total_hours:.2f} hr within {win["min_hours"]:.0f}–{win["max_hours"]:.0f} hr {organ_key} window)'
    else:
        status_tier = 'BORDERLINE'
        label = f'FEASIBLE / BORDERLINE ({total_hours:.2f} hr within {win["min_hours"]:.0f}–{win["max_hours"]:.0f} hr {organ_key} limit)'

    return {
        'organ': organ_key,
        'min_survival_hours': win['min_hours'],
        'max_survival_hours': win['max_hours'],
        'optimal_minutes': optimal_max,
        'maximum_minutes': maximum,
        'elapsed_minutes': round(elapsed, 1),
        'estimated_minutes': round(estimated, 1),
        'total_minutes': round(total_minutes, 1),
        'total_hours': total_hours,
        'remaining_minutes': remaining,
        'remaining_hours': remaining_hours,
        'feasible': feasible,
        'within_optimal': within_optimal,
        'status_tier': status_tier,
        'label': label,
        'disclaimer': 'Clinical preservation guideline (overall 4–36 hrs; Kidney 24–36 hrs, Heart 4–6 hrs); final transfer decision rests with the clinical team.'
    }

=======
def _heuristic(node,destination):
    a,b=CITY_COORDS[node],CITY_COORDS[destination]
    dx=(a[0]-b[0])*111; dy=(a[1]-b[1])*104
    return math.hypot(dx,dy)/90.0


def _path_cost(path,traffic_factor=1.0,overrides=None):
    distance=hours=0.0; overrides=overrides or {}
    for a,b in zip(path,path[1:]):
        km,speed,base=EDGES[a][b]
        # Preserve each road's base factor, then apply scenario traffic globally.
        edge_factor=base*normalise_traffic(traffic_factor)
        if f'{a}->{b}' in overrides: edge_factor=normalise_traffic(overrides[f'{a}->{b}'])
        distance += km; hours += edge_time_hours(km,speed,edge_factor)
    return distance,hours


def alternative_routes(src,dst,traffic_factor=1.0,overrides=None):
    candidates=[]
    if dst in EDGES.get(src,{}): candidates.append([src,dst])
    for mid in EDGES:
        if mid not in (src,dst) and mid in EDGES.get(src,{}) and dst in EDGES.get(mid,{}): candidates.append([src,mid,dst])
    # Also permit two intermediate nodes so the optimizer has real alternatives.
    for a in EDGES.get(src,{}):
        for b in EDGES.get(a,{}):
            if b not in (src,dst,a) and dst in EDGES.get(b,{}): candidates.append([src,a,b,dst])
    rows=[]; seen=set()
    for path in candidates:
        key=tuple(path)
        if key in seen: continue
        seen.add(key); distance,hours=_path_cost(path,traffic_factor,overrides)
        rows.append({'nodes':path,'distance_km':round(distance,2),'travel_hours':round(hours,3),'optimal':False})
    rows=sorted(rows,key=lambda x:x['travel_hours'])
    if rows: rows[0]['optimal']=True
    return rows


def _astar(source,destination,traffic_factor=1.0,overrides=None):
    if source==destination:
        return {'distance_km':0.0,'travel_hours':0.0,'nodes':[source],'algorithm':'A* (travel-time weighted)','alternatives':[],'route_points':[list(CITY_COORDS[source])], 'provider':'Offline academic A* graph'}
    overrides=overrides or {}; queue=[(_heuristic(source,destination),0.0,source,[source],0.0)]; best={}
    while queue:
        _,cost,node,path,distance=heapq.heappop(queue)
        if node in best and best[node] <= cost: continue
        best[node]=cost
        if node==destination:
            alts=alternative_routes(source,destination,traffic_factor,overrides)
            return {'distance_km':round(distance,2),'travel_hours':round(cost,3),'nodes':path,'algorithm':'A* (travel-time weighted)','alternatives':alts,'route_points':[list(CITY_COORDS[n]) for n in path], 'provider':'Offline academic A* graph'}
        for nxt,(km,speed,base) in EDGES.get(node,{}).items():
            factor=base*normalise_traffic(traffic_factor)
            if f'{node}->{nxt}' in overrides: factor=normalise_traffic(overrides[f'{node}->{nxt}'])
            step=edge_time_hours(km,speed,factor)
            heapq.heappush(queue,(cost+step+_heuristic(nxt,destination),cost+step,nxt,path+[nxt],distance+km))
    raise ValueError('No route exists in the configured transport graph.')


def _osrm_route(source_info,destination_info):
    """Best-effort real road routing using OSRM/OpenStreetMap geometry."""
    if os.getenv('ENABLE_LIVE_ROUTING','0')!='1': return None
    a=source_info['coordinates']; b=destination_info['coordinates']
    url=f'https://router.project-osrm.org/route/v1/driving/{a[1]},{a[0]};{b[1]},{b[0]}?overview=full&geometries=geojson&alternatives=true&steps=false'
    try:
        req=Request(url,headers={'User-Agent':'LifeLink-AI-BTech-Academic/1.0'})
        with urlopen(req,timeout=6) as response: data=json.loads(response.read().decode('utf-8'))
        routes=data.get('routes') or []
        if not routes: return None
        primary=routes[0]
        alts=[]
        for r in routes:
            coords=r.get('geometry',{}).get('coordinates',[])
            alts.append({'nodes':[source_info['city'],destination_info['city']], 'distance_km':round(r.get('distance',0)/1000,2),'travel_hours':round(r.get('duration',0)/3600,3),'optimal':r is primary,'route_points':[[float(y),float(x)] for x,y in coords]})
        return {'distance_km':round(primary.get('distance',0)/1000,2),'travel_hours':round(primary.get('duration',0)/3600,3),'nodes':[source_info['city'],destination_info['city']], 'algorithm':'OSRM road routing (OpenStreetMap)','alternatives':alts,'route_points':[[float(y),float(x)] for x,y in primary.get('geometry',{}).get('coordinates',[])], 'provider':'OSRM/OpenStreetMap'}
    except Exception:
        return None


def find_fastest_route(source,destination,traffic_overrides=None,traffic_factor=1.0):
    src_info,dst_info=geocode_location(source),geocode_location(destination)
    src=src_info['city'] if src_info else None; dst=dst_info['city'] if dst_info else None
    if not src or not dst:
        raise ValueError('Enter a supported demo city/hospital: Pune, Nashik, Mumbai, Ahmednagar, Sinnar, Shirdi or Thane. You can enable optional geocoding with ENABLE_GEOCODING=1.')
    live=_osrm_route(src_info,dst_info)
    if live:
        # Apply academic scenario factor to the live baseline because OSRM does not provide live traffic here.
        factor=normalise_traffic(traffic_factor)
        if factor != 1.0:
            live['travel_hours']=round(live['travel_hours']*factor,3)
            for row in live['alternatives']: row['travel_hours']=round(row['travel_hours']*factor,3)
        return live
    return _astar(src,dst,traffic_factor,traffic_overrides)


def calculate_eta(travel_hours,departure=None): return (departure or datetime.utcnow())+timedelta(hours=float(travel_hours))


def check_transport_feasibility(organ,travel_hours,harvest_hours=0):
    maximum=ORGAN_MAX_MINUTES.get(organ,180); elapsed=max(0.0,float(harvest_hours or 0))*60; estimated=float(travel_hours)*60; available=max(0.0,maximum-elapsed)
    return {'maximum_minutes':maximum,'estimated_minutes':round(estimated,1),'remaining_minutes':round(available-estimated,1),'feasible':estimated<=available,'label':'TRANSPORT FEASIBLE' if estimated<=available else 'TRANSPORT NOT FEASIBLE','disclaimer':'Academic configurable parameter; not a medically validated organ-preservation limit.'}
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad

TRANSPORT_MODES = {
    'GROUND': {'speed_factor': 1.0, 'cost_factor': 1.0, 'risk_factor': 1.0},
    'EMERGENCY_GROUND': {'speed_factor': 0.82, 'cost_factor': 1.8, 'risk_factor': 0.9},
    'AIR_AMBULANCE': {'speed_factor': 0.35, 'cost_factor': 6.0, 'risk_factor': 0.7},
}

<<<<<<< HEAD

def estimate_transport_mode(travel_hours, mode='GROUND'):
    cfg = TRANSPORT_MODES.get(str(mode).upper(), TRANSPORT_MODES['GROUND'])
    adjusted = max(0.05, float(travel_hours) * cfg['speed_factor'])
    mins = int(round(adjusted * 60))
    formatted = f"{mins // 60} hr {mins % 60} min" if mins >= 60 else f"{mins} min"
    return {
        'mode': mode.upper(),
        'travel_hours': round(adjusted, 3),
        'eta_formatted': formatted,
        'cost_index': round(cfg['cost_factor'], 2),
        'risk_index': round(cfg['risk_factor'], 2)
    }


def compare_transport_modes(travel_hours):
    rows = [estimate_transport_mode(travel_hours, m) for m in TRANSPORT_MODES]
    return sorted(rows, key=lambda x: x['travel_hours'])


def route_scenario(source, destination, traffic='LOW'):
    """Applies traffic scenario across the Maharashtra road network."""
    factor = normalise_traffic(traffic)
    src_info = geocode_location(source)
    dst_info = geocode_location(destination)
    src = src_info['city'] if src_info else None
    dst = dst_info['city'] if dst_info else None
    if not src or not dst:
        raise ValueError('Supported academic routing covers all 36 Maharashtra districts (Pune, Nashik, Mumbai, Ahmednagar, Nagpur, etc.).')
    overrides = {f'{a}->{b}': factor for a in EDGES for b in EDGES[a]}
    return find_fastest_route(src, dst, overrides)


def calculate_transport_risk(feasibility, traffic='LOW', mode='GROUND'):
    traffic_penalty = {'LOW': 5, 'MEDIUM': 20, 'HIGH': 40, 'VERY_HIGH': 65}.get(str(traffic).upper(), 20)
    mode_bonus = {'AIR_AMBULANCE': -12, 'EMERGENCY_GROUND': -6, 'GROUND': 0}.get(str(mode).upper(), 0)
    max_m = max(1, float(feasibility.get('maximum_minutes') or 1))
    remaining = float(feasibility.get('remaining_minutes') or 0)
    time_pressure = max(0, min(100, 100 * (1 - max(0, remaining) / max_m)))
    score = max(0, min(100, 0.55 * time_pressure + 0.35 * traffic_penalty + 10 + mode_bonus))
    label = 'LOW' if score < 30 else 'MEDIUM' if score < 60 else 'HIGH'
    return {
        'score': round(score, 1),
        'label': label,
        'disclaimer': 'Academic configurable operational-risk heuristic; not a medical risk prediction.'
    }


TRANSPORT_STATUS_FLOW = {
    'PENDING': ['APPROVED', 'CANCELLED'],
    'APPROVED': ['READY_FOR_DISPATCH', 'CANCELLED'],
    'ROUTE_CALCULATED': ['READY_FOR_DISPATCH', 'READY_FOR_TRANSPORT', 'IN_TRANSIT', 'CANCELLED'],
    'READY_FOR_DISPATCH': ['IN_TRANSIT', 'DELAYED', 'CANCELLED'],
    'READY_FOR_TRANSPORT': ['IN_TRANSIT', 'DELAYED', 'CANCELLED'],
    'IN_TRANSIT': ['DELAYED', 'DELIVERED', 'ARRIVED', 'CANCELLED'],
    'DELAYED': ['IN_TRANSIT', 'DELIVERED', 'CANCELLED'],
    'ARRIVED': ['DELIVERED', 'COMPLETED'],
    'DELIVERED': ['COMPLETED'],
    'COMPLETED': [],
    'CANCELLED': [],
}

TRANSPORT_STATUS_LABELS = {
    'PENDING': 'Pending',
    'APPROVED': 'Approved',
    'ROUTE_CALCULATED': 'Approved',
    'READY_FOR_DISPATCH': 'Ready for Dispatch',
    'READY_FOR_TRANSPORT': 'Ready for Dispatch',
    'IN_TRANSIT': 'In Transit',
    'DELAYED': 'Delayed',
    'ARRIVED': 'Delivered',
    'DELIVERED': 'Delivered',
    'COMPLETED': 'Delivered',
    'CANCELLED': 'Cancelled',
}


def format_transport_status(raw_status):
    key = str(raw_status or 'PENDING').upper().strip()
    return TRANSPORT_STATUS_LABELS.get(key, key.replace('_', ' ').title())


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance between two WGS84 coordinates in kilometers."""
    r = 6371.0
    p1, p2 = math.radians(float(lat1)), math.radians(float(lat2))
    dp = math.radians(float(lat2) - float(lat1))
    dl = math.radians(float(lon2) - float(lon1))
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return round(2.0 * r * math.asin(min(1.0, math.sqrt(a))), 2)


def validate_gps_coordinates(lat, lon):
    """Validate live GPS coordinates strictly; never accept NaN, out-of-range, or null-island (0, 0)."""
    try:
        la = float(lat)
        lo = float(lon)
    except (TypeError, ValueError):
        return None
    if math.isnan(la) or math.isnan(lo) or math.isinf(la) or math.isinf(lo):
        return None
    if not (-90.0 <= la <= 90.0 and -180.0 <= lo <= 180.0):
        return None
    if abs(la) < 1e-6 and abs(lo) < 1e-6:
        return None
    return round(la, 6), round(lo, 6)


def polyline_progress(coords_list, cur_lat, cur_lon, total_distance_km=None):
    """Estimate route completion percentage and remaining distance from vehicle GPS position."""
    if not coords_list or len(coords_list) < 2:
        return {'progress_pct': 0.0, 'remaining_km': float(total_distance_km or 0.0), 'off_route_km': 0.0}
    start_lat, start_lon = coords_list[0]
    end_lat, end_lon = coords_list[-1]
    direct_to_end = haversine_km(cur_lat, cur_lon, end_lat, end_lon)
    direct_from_start = haversine_km(start_lat, start_lon, cur_lat, cur_lon)
    total_direct = max(0.5, haversine_km(start_lat, start_lon, end_lat, end_lon))
    # Closest segment projection / vertex distance
    best_dist = min(haversine_km(cur_lat, cur_lon, pt[0], pt[1]) for pt in coords_list)
    if direct_to_end <= 1.0:
        pct = 100.0
    elif total_direct > 0:
        raw_ratio = direct_from_start / max(0.5, direct_from_start + direct_to_end)
        pct = max(0.0, min(99.5, raw_ratio * 100.0))
    else:
        pct = 0.0
    base_total = float(total_distance_km or total_direct)
    remaining = round(max(0.0, base_total * (1.0 - pct / 100.0)), 2)
    return {
        'progress_pct': round(pct, 1),
        'remaining_km': remaining,
        'off_route_km': round(best_dist, 2),
    }


def _decode_google_polyline(encoded):
    points = []
    index = lat = lng = 0
    while index < len(encoded):
        for is_lng in (False, True):
            shift = result = 0
            while True:
                b = ord(encoded[index]) - 63
                index += 1
                result |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            d = ~(result >> 1) if (result & 1) else (result >> 1)
            if is_lng:
                lng += d
            else:
                lat += d
        points.append([round(lat / 1e5, 6), round(lng / 1e5, 6)])
    return points


def _fetch_live_provider_routes(src_lat, src_lon, dst_lat, dst_lon, src_label, dst_label):
    """Fetch routes from external routing provider only when configured via env vars."""
    provider = os.getenv('ROUTING_PROVIDER', '').strip().upper()
    api_key = os.getenv('ROUTING_API_KEY', '').strip()
    if provider == 'GOOGLE' and api_key:
        url = (
            f"https://maps.googleapis.com/maps/api/directions/json"
            f"?origin={src_lat},{src_lon}&destination={dst_lat},{dst_lon}"
            f"&alternatives=true&departure_time=now&key={quote_plus(api_key)}"
        )
        req = Request(url, headers={'User-Agent': 'LifeLink-AI/2.0'})
        with urlopen(req, timeout=5) as resp:
            payload = json.loads(resp.read().decode('utf-8'))
        if payload.get('status') != 'OK' or not payload.get('routes'):
            raise RuntimeError(f"Google Directions error: {payload.get('status')}")
        routes = []
        for idx, r in enumerate(payload['routes'][:4]):
            leg = r['legs'][0]
            dist_km = round(leg['distance']['value'] / 1000.0, 2)
            base_sec = leg['duration']['value']
            traf_sec = leg.get('duration_in_traffic', {}).get('value')
            used_sec = traf_sec or base_sec
            ratio = used_sec / max(1.0, base_sec)
            traf_cond = 'HIGH' if ratio >= 1.35 else ('MEDIUM' if ratio >= 1.12 else 'LOW')
            hrs = round(used_sec / 3600.0, 3)
            mins = int(round(used_sec / 60.0))
            pts = _decode_google_polyline(r['overview_polyline']['points'])
            routes.append({
                'index': idx,
                'label': r.get('summary') or f'Route {idx + 1}',
                'nodes': [src_label, r.get('summary') or f'Corridor {idx + 1}', dst_label],
                'coordinates': pts,
                'distance_km': dist_km,
                'travel_hours': hrs,
                'travel_minutes': mins,
                'eta_formatted': f"{mins // 60} hr {mins % 60} min" if mins >= 60 else f"{mins} min",
                'traffic_condition': traf_cond,
                'route_status': 'DELAYED' if traf_cond == 'HIGH' else 'AVAILABLE',
                'algorithm': 'Google Directions API (Live Traffic)',
                'data_source': 'LIVE_API',
                'is_live_traffic': traf_sec is not None,
            })
        return routes, 'LIVE_API', None
    if provider == 'OSRM':
        base_url = os.getenv('OSRM_BASE_URL', 'https://router.project-osrm.org').rstrip('/')
        url = (
            f"{base_url}/route/v1/driving/"
            f"{src_lon},{src_lat};{dst_lon},{dst_lat}"
            f"?alternatives=3&overview=full&geometries=geojson"
        )
        req = Request(url, headers={'User-Agent': 'LifeLink-AI/2.0'})
        with urlopen(req, timeout=5) as resp:
            payload = json.loads(resp.read().decode('utf-8'))
        if payload.get('code') != 'Ok' or not payload.get('routes'):
            raise RuntimeError(f"OSRM error: {payload.get('code')}")
        routes = []
        for idx, r in enumerate(payload['routes'][:4]):
            dist_km = round(r['distance'] / 1000.0, 2)
            hrs = round(r['duration'] / 3600.0, 3)
            mins = int(round(r['duration'] / 60.0))
            coords = [[round(c[1], 6), round(c[0], 6)] for c in r['geometry']['coordinates']]
            routes.append({
                'index': idx,
                'label': f"OSRM Highway Path {idx + 1}",
                'nodes': [src_label, f"OSRM Corridor {idx + 1}", dst_label],
                'coordinates': coords,
                'distance_km': dist_km,
                'travel_hours': hrs,
                'travel_minutes': mins,
                'eta_formatted': f"{mins // 60} hr {mins % 60} min" if mins >= 60 else f"{mins} min",
                'traffic_condition': 'UNAVAILABLE',
                'route_status': 'AVAILABLE',
                'algorithm': 'OSRM Road Routing (Distance/Speed)',
                'data_source': 'LIVE_API',
                'is_live_traffic': False,
            })
        return routes, 'LIVE_API', None
    return None, 'A_STAR_FALLBACK', 'External routing provider disabled (ROUTING_PROVIDER env var not set).'


def plan_routes_with_live_fallback(
    src_city,
    dst_city,
    src_lat=None,
    src_lon=None,
    dst_lat=None,
    dst_lon=None,
    src_label=None,
    dst_label=None,
    traffic='LOW',
    mode='GROUND',
    organ='Kidney',
    harvest_hours=0.0,
    blocked_nodes=None,
    blocked_route_index=None,
):
    """
    Evaluate multiple routes between verified hospital coordinates.
    Uses external routing API only when configured and reachable; otherwise uses A* fallback
    and explicitly flags data_source and is_live_traffic so fallback data is never disguised as live.
    """
    blocked_set = {str(x).strip().lower() for x in (blocked_nodes or []) if str(x).strip()}
    s_info = geocode_location(src_city)
    d_info = geocode_location(dst_city)
    s_city_canon = s_info['city'] if s_info else None
    d_city_canon = d_info['city'] if d_info else None

    if src_lat is None or src_lon is None:
        if not s_info:
            raise ValueError(f'Verified coordinates not found for source hospital "{src_city}".')
        src_lat, src_lon = s_info['lat'], s_info['lon']
    if dst_lat is None or dst_lon is None:
        if not d_info:
            raise ValueError(f'Verified coordinates not found for destination hospital "{dst_city}".')
        dst_lat, dst_lon = d_info['lat'], d_info['lon']

    s_label = src_label or s_city_canon or src_city
    d_label = dst_label or d_city_canon or dst_city
    traf_upper = str(traffic or 'LOW').upper()
    mode_upper = str(mode or 'GROUND').upper()
    speed_factor = TRANSPORT_MODES.get(mode_upper, TRANSPORT_MODES['GROUND'])['speed_factor']

    routes = []
    data_source = 'A_STAR_FALLBACK'
    provider_note = None

    try:
        live_routes, data_source, provider_note = _fetch_live_provider_routes(
            src_lat, src_lon, dst_lat, dst_lon, s_label, d_label
        )
        if live_routes:
            routes = live_routes
    except Exception as exc:
        provider_note = f'Live routing provider failed ({exc}); fell back to verified A* highway graph.'
        data_source = 'A_STAR_FALLBACK'

    if not routes:
        data_source = 'A_STAR_FALLBACK'
        traf_mult = normalise_traffic(traf_upper)
        highway_speed_kmh = 62.0

        def _build_accurate_coord_route(idx, nodes, coords, label_suffix):
            seg_rows = []
            total_road_km = 0.0
            total_straight_km = 0.0
            for i in range(len(coords) - 1):
                skm = haversine_km(coords[i][0], coords[i][1], coords[i + 1][0], coords[i + 1][1])
                rkm = round(skm * 1.24, 2)
                total_straight_km += skm
                total_road_km += rkm
                seg_rows.append({
                    'from': nodes[i],
                    'to': nodes[i + 1],
                    'straight_km': round(skm, 1),
                    'road_km': round(rkm, 1),
                })
            dist_km = round(max(1.0, total_road_km), 1)
            straight_km = round(max(1.0, total_straight_km), 1)
            adj_hrs = round(max(0.05, (dist_km / highway_speed_kmh) * traf_mult * speed_factor), 3)
            mins = max(1, int(round(adj_hrs * 60)))
            return {
                'index': idx,
                'label': label_suffix,
                'nodes': nodes,
                'coordinates': coords,
                'segment_distances': seg_rows,
                'distance_km': dist_km,
                'straight_distance_km': straight_km,
                'travel_hours': adj_hrs,
                'travel_minutes': mins,
                'eta_formatted': f"{mins // 60} hr {mins % 60} min" if mins >= 60 else f"{mins} min",
                'traffic_condition': traf_upper,
                'route_status': 'DELAYED' if traf_upper in ('HIGH', 'VERY_HIGH') else 'AVAILABLE',
                'algorithm': 'Geodetic Highway Calibration (Actual Hospital Coordinates)',
                'data_source': 'A_STAR_FALLBACK',
                'is_live_traffic': False,
            }

        candidate_paths = []
        seen_keys = set()

        def _add_candidate(raw_nodes):
            key = tuple(raw_nodes)
            if key in seen_keys or len(raw_nodes) < 2:
                return
            seen_keys.add(key)
            coords = []
            for n_idx, n in enumerate(raw_nodes):
                if n_idx == 0:
                    coords.append([float(src_lat), float(src_lon)])
                elif n_idx == len(raw_nodes) - 1:
                    coords.append([float(dst_lat), float(dst_lon)])
                elif n in CITY_COORDS:
                    coords.append([float(CITY_COORDS[n][0]), float(CITY_COORDS[n][1])])
            if len(coords) == len(raw_nodes):
                candidate_paths.append((raw_nodes, coords))

        # 1. Direct express corridor between exact verified hospital coordinates
        _add_candidate([s_label, d_label])

        # 2. Alternative Maharashtra highway corridors via verified intermediate districts
        if s_city_canon and d_city_canon and s_city_canon != d_city_canon:
            scen = route_scenario(s_city_canon, d_city_canon, traf_upper)
            for alt in (scen.get('alternatives') or []) + [{'nodes': scen['nodes']}]:
                raw_n = list(alt.get('nodes') or [])
                if len(raw_n) >= 2:
                    raw_n[0] = s_label
                    raw_n[-1] = d_label
                    _add_candidate(raw_n)

        raw_built = []
        for raw_nodes, coords in candidate_paths:
            via = ' -> '.join(raw_nodes[1:-1]) if len(raw_nodes) > 2 else 'Direct Expressway'
            raw_built.append(_build_accurate_coord_route(0, raw_nodes, coords, via))

        # Rank routes by actual coordinate road distance & travel time so shortest/fastest is always Route #1
        raw_built.sort(key=lambda item: (item['travel_minutes'], item['distance_km']))
        routes = []
        for idx, item in enumerate(raw_built[:4]):
            item['index'] = idx
            item['label'] = f"Route {idx + 1} via {item['label']}"
            routes.append(item)

    # Apply blocked route & cold-ischemia checks cleanly across all routes
    organ_key, win = get_organ_survival_window(organ)
    elapsed_min = max(0.0, float(harvest_hours or 0.0)) * 60.0
    max_allowed = float(win['max_minutes']) - elapsed_min
    optimal_allowed = float(win['optimal_minutes']) - elapsed_min
    for r in routes:
        idx = r['index']
        intermediate_lowers = {str(n).strip().lower() for n in r['nodes'][1:-1]}
        hit_blocked_node = bool(blocked_set & intermediate_lowers)
        hit_blocked_idx = (blocked_route_index is not None and str(blocked_route_index) != '' and int(blocked_route_index) == idx)
        r['within_viability_window'] = (r['travel_minutes'] <= max_allowed)
        r['within_optimal_window'] = (r['travel_minutes'] <= optimal_allowed)
        r['total_ischemic_hours'] = round((r['travel_minutes'] + elapsed_min) / 60.0, 2)
        r['remaining_hours'] = round((max_allowed - r['travel_minutes']) / 60.0, 2)
        r['organ'] = organ_key
        r['survival_window_label'] = f"{int(win['min_hours'])}–{int(win['max_hours'])} hr"
        if hit_blocked_node or hit_blocked_idx:
            r['route_status'] = 'BLOCKED'
            r['blocked_reason'] = (
                f"Corridor blocked via {', '.join(sorted(blocked_set & intermediate_lowers))}"
                if hit_blocked_node else 'Marked blocked / incident reported'
            )
        elif not r['within_viability_window']:
            r['route_status'] = 'UNSUITABLE'
            r['blocked_reason'] = (
                f"Total time {r['total_ischemic_hours']:.1f}h exceeds {organ_key} {int(win['min_hours'])}–{int(win['max_hours'])}h limit (consider Air Ambulance)"
            )
        r['is_best'] = False

    non_blocked = [r for r in routes if r['route_status'] != 'BLOCKED']
    feasible_routes = [r for r in non_blocked if r['route_status'] in ('AVAILABLE', 'DELAYED')]
    pool = feasible_routes if feasible_routes else non_blocked

    # Rank routes: within viability window first, AVAILABLE before DELAYED, min travel_minutes, min distance_km
    status_rank = {'AVAILABLE': 0, 'DELAYED': 1, 'UNSUITABLE': 2}
    pool_sorted = sorted(
        pool,
        key=lambda r: (
            0 if r['within_viability_window'] else 1,
            status_rank.get(r['route_status'], 3),
            r['travel_minutes'],
            r['distance_km'],
        )
    )
    best_route = pool_sorted[0] if pool_sorted else (routes[0] if routes else None)
    if best_route and best_route['route_status'] != 'BLOCKED':
        best_route['is_best'] = True

    primary_blocked = bool(routes and routes[0]['route_status'] in ('BLOCKED', 'UNSUITABLE'))
    fallback_suggestion = None
    if primary_blocked and best_route and best_route['index'] != 0:
        fallback_suggestion = (
            f"Primary route ({routes[0]['label']}) is {routes[0]['route_status']}. "
            f"Recommended next best route: {best_route['label']} "
            f"({best_route['distance_km']} km, {best_route['eta_formatted']})."
        )
    elif primary_blocked and not feasible_routes:
        fallback_suggestion = (
            f"No ground route meets the {organ_key} {int(win['min_hours'])}–{int(win['max_hours'])} hr "
            f"({int(win['max_minutes'])} min) survival threshold. Consider Emergency Air Ambulance."
        )

    return {
        'source': s_label,
        'destination': d_label,
        'source_coords': [float(src_lat), float(src_lon)],
        'destination_coords': [float(dst_lat), float(dst_lon)],
        'routes': routes,
        'best_route_index': best_route['index'] if best_route else 0,
        'best_route': best_route,
        'primary_blocked': primary_blocked,
        'fallback_suggestion': fallback_suggestion,
        'data_source': data_source,
        'is_live_traffic': any(bool(r.get('is_live_traffic')) for r in routes),
        'provider_note': provider_note,
    }

=======
def estimate_transport_mode(travel_hours, mode='GROUND'):
    cfg=TRANSPORT_MODES.get(str(mode).upper(), TRANSPORT_MODES['GROUND'])
    adjusted=max(0.05,float(travel_hours)*cfg['speed_factor'])
    return {'mode':mode.upper(),'travel_hours':round(adjusted,3),'cost_index':round(cfg['cost_factor'],2),'risk_index':round(cfg['risk_factor'],2)}

def compare_transport_modes(travel_hours): return sorted([estimate_transport_mode(travel_hours,m) for m in TRANSPORT_MODES],key=lambda x:x['travel_hours'])

def route_scenario(source,destination,traffic='LOW'):
    return find_fastest_route(source,destination,traffic_factor=normalise_traffic(traffic))

def calculate_transport_risk(feasibility, traffic='LOW', mode='GROUND'):
    traffic_penalty={'LOW':5,'MEDIUM':20,'HIGH':40,'VERY_HIGH':65}.get(str(traffic).upper(),20)
    mode_bonus={'AIR_AMBULANCE':-12,'EMERGENCY_GROUND':-6,'GROUND':0}.get(str(mode).upper(),0)
    max_m=max(1,float(feasibility.get('maximum_minutes') or 1)); remaining=float(feasibility.get('remaining_minutes') or 0)
    time_pressure=max(0,min(100,100*(1-max(0,remaining)/max_m)))
    score=max(0,min(100,0.55*time_pressure+0.35*traffic_penalty+10+mode_bonus))
    label='LOW' if score<30 else 'MEDIUM' if score<60 else 'HIGH'
    return {'score':round(score,1),'label':label,'disclaimer':'Academic configurable operational-risk heuristic; not a medical risk prediction.'}
>>>>>>> c49466be100cc79dae50692ac8e1739e4d0ee4ad
