"""
services/routing_service.py - Smart Safe Route Recommendation for SheSafe.
Uses OpenStreetMap Nominatim for geocoding and OSRM for real alternative routes,
then evaluates each route against reported incidents in the database.
"""

import math
import re
import httpx

# Quick built-in coordinates for common demo/Indian landmarks if Nominatim is slow/offline
KNOWN_PLACES = {
    "mg road, bengaluru": (12.9756, 77.6066, "MG Road, Bengaluru"),
    "indiranagar, bengaluru": (12.9784, 77.6408, "Indiranagar, Bengaluru"),
    "koramangala, bengaluru": (12.9352, 77.6245, "Koramangala, Bengaluru"),
    "majestic, bengaluru": (12.9767, 77.5713, "Majestic, Bengaluru"),
    "andheri station, mumbai": (19.1197, 72.8464, "Andheri Station, Mumbai"),
    "bandra west, mumbai": (19.0596, 72.8295, "Bandra West, Mumbai"),
    "connaught place, delhi": (28.6315, 77.2167, "Connaught Place, Delhi"),
    "hauz khas, delhi": (28.5494, 77.2001, "Hauz Khas, Delhi"),
    "sector 18, noida": (28.5708, 77.3261, "Sector 18, Noida"),
}

HEADERS = {"User-Agent": "SheSafe-WomenSafetyPlatform/1.0"}


def haversine_km(lat1, lon1, lat2, lon2):
    """Calculate great-circle distance in kilometers between two lat/lon points."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def geocode_place(query):
    """
    Convert a place name or 'lat, lon' string into (lat, lon, display_name).
    Returns None if not found.
    """
    if not query:
        return None
    cleaned = query.strip()

    # Support direct "lat, lon" input
    coord_match = re.match(r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$", cleaned)
    if coord_match:
        lat, lon = float(coord_match.group(1)), float(coord_match.group(2))
        if -90 <= lat <= 90 and -180 <= lon <= 180:
            return (lat, lon, f"{lat:.4f}, {lon:.4f}")

    # Check known places cache first
    key = cleaned.lower()
    if key in KNOWN_PLACES:
        return KNOWN_PLACES[key]

    try:
        resp = httpx.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": cleaned, "format": "json", "limit": 1},
            headers=HEADERS,
            timeout=10.0,
        )
        resp.raise_for_status()
        results = resp.json()
        if results:
            return (float(results[0]["lat"]), float(results[0]["lon"]), results[0]["display_name"])
    except Exception:
        pass
    return None


def _evaluate_route_safety(coords, incidents, proximity_km=0.5):
    """
    Evaluate how many reported incidents lie within `proximity_km` of a route.
    `coords` is a list of [lon, lat] pairs from GeoJSON.
    """
    if not coords:
        return 100, []

    # Sample up to 80 evenly spaced points along the route for fast distance checks
    step = max(1, len(coords) // 80)
    sampled = coords[::step]

    severity_weights = {"High": 12, "Medium": 7, "Low": 4}
    nearby_incidents = []
    penalty = 0.0

    for inc in incidents:
        if inc.get("status") == "Rejected":
            continue
        ilat = inc.get("latitude")
        ilon = inc.get("longitude")
        if ilat is None or ilon is None:
            continue

        min_dist = min(haversine_km(pt[1], pt[0], float(ilat), float(ilon)) for pt in sampled)
        if min_dist <= proximity_km:
            weight = severity_weights.get(inc.get("severity", "Medium"), 7)
            if inc.get("status") == "Verified":
                weight *= 1.25
            penalty += weight
            nearby_incidents.append({
                "id": inc.get("id"),
                "location": inc.get("location"),
                "incident_type": inc.get("incident_type"),
                "severity": inc.get("severity", "Medium"),
                "status": inc.get("status", "Pending"),
                "latitude": float(ilat),
                "longitude": float(ilon),
                "distance_m": round(min_dist * 1000),
            })

    safety_score = max(10, round(100 - min(penalty, 90)))
    return safety_score, nearby_incidents


def get_safe_routes(start_query, end_query, incidents):
    """
    Fetch real alternative routes from OSRM and rank them by safety score,
    distance, and travel time, with clear explanations and a safety disclaimer.
    """
    start_geo = geocode_place(start_query)
    if not start_geo:
        return {"error": f"Could not find starting location: '{start_query}'. Try adding a city name or 'lat, lon'."}

    end_geo = geocode_place(end_query)
    if not end_geo:
        return {"error": f"Could not find destination: '{end_query}'. Try adding a city name or 'lat, lon'."}

    s_lat, s_lon, s_name = start_geo
    e_lat, e_lon, e_name = end_geo

    osrm_data = None
    for profile in ("foot", "driving"):
        try:
            url = (
                f"https://router.project-osrm.org/route/v1/{profile}/"
                f"{s_lon},{s_lat};{e_lon},{e_lat}"
                f"?alternatives=true&overview=full&geometries=geojson"
            )
            resp = httpx.get(url, headers=HEADERS, timeout=12.0)
            resp.raise_for_status()
            data = resp.json()
            if data.get("code") == "Ok" and data.get("routes"):
                osrm_data = (data["routes"], profile)
                break
        except Exception:
            continue

    if not osrm_data:
        return {
            "error": (
                "Unable to fetch live route geometry from OpenStreetMap OSRM right now. "
                "Please check your internet connection and try again."
            )
        }

    raw_routes, profile_used = osrm_data
    evaluated = []

    for idx, r in enumerate(raw_routes[:3]):
        coords = r["geometry"]["coordinates"]  # [lon, lat]
        dist_km = round(r["distance"] / 1000.0, 2)
        duration_min = max(1, round(r["duration"] / 60.0))
        safety_score, nearby = _evaluate_route_safety(coords, incidents)

        # Convert [lon, lat] -> [lat, lon] for Leaflet polyline
        latlngs = [[pt[1], pt[0]] for pt in coords]

        evaluated.append({
            "route_index": idx + 1,
            "profile": profile_used,
            "distance_km": dist_km,
            "duration_min": duration_min,
            "safety_score": safety_score,
            "nearby_count": len(nearby),
            "nearby_incidents": nearby,
            "coordinates": latlngs,
        })

    # Rank primarily by highest safety_score, then shortest duration
    evaluated.sort(key=lambda x: (-x["safety_score"], x["duration_min"]))

    for rank, route in enumerate(evaluated):
        route["is_recommended"] = (rank == 0)
        if route["nearby_count"] == 0:
            reason = (
                f"No reported incidents within 500m of this {route['distance_km']} km route "
                f"(~{route['duration_min']} min)."
            )
        else:
            cats = ", ".join(sorted({inc["incident_type"] for inc in route["nearby_incidents"]}))
            reason = (
                f"{route['nearby_count']} reported incident(s) ({cats}) within 500m. "
                f"Distance: {route['distance_km']} km (~{route['duration_min']} min)."
            )
        if route["is_recommended"]:
            route["explanation"] = f"Recommended: Highest relative safety score ({route['safety_score']}/100) among available routes. {reason}"
        else:
            route["explanation"] = f"Alternative route (Safety score: {route['safety_score']}/100). {reason}"

    return {
        "start": {"lat": s_lat, "lon": s_lon, "name": s_name},
        "end": {"lat": e_lat, "lon": e_lon, "name": e_name},
        "routes": evaluated,
        "disclaimer": (
            "Disclaimer: Route recommendations are based on historical community reports and distance/time data. "
            "No route can be guaranteed completely safe. Prefer well-lit, populated streets and share your live trip with trusted contacts."
        ),
    }
