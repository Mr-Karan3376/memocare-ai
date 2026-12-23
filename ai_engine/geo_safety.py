"""Safe-zone Haversine geofencing and Google Maps turn-by-turn Route-Home generator."""
import math
from typing import Any
from urllib.parse import urlencode

EARTH_RADIUS_M = 6_371_000.0


def validate_coordinates(lat: Any, lng: Any) -> tuple[float, float]:
    if isinstance(lat, bool) or isinstance(lng, bool):
        raise ValueError("Coordinates must be numeric, not boolean.")
    try:
        lat_f = float(lat)
        lng_f = float(lng)
    except (TypeError, ValueError) as exc:
        raise ValueError("Latitude and longitude must be valid numbers.") from exc
    if not (math.isfinite(lat_f) and math.isfinite(lng_f)):
        raise ValueError("Latitude and longitude must be finite numbers (NaN/Infinity rejected).")
    if not (-90.0 <= lat_f <= 90.0) or not (-180.0 <= lng_f <= 180.0):
        raise ValueError("Coordinates out of bounds (lat: -90..90, lng: -180..180).")
    return lat_f, lng_f


def haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Computes great-circle distance in meters between two WGS84 coordinates."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lam = math.radians(lng2 - lng1)
    a = math.sin(d_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lam / 2.0) ** 2
    return 2.0 * EARTH_RADIUS_M * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def build_google_maps_route_url(
    home_lat: float,
    home_lng: float,
    current_lat: float | None = None,
    current_lng: float | None = None,
    travel_mode: str = "walking",
) -> str:
    """Generates a direct Google Maps turn-by-turn navigation link back to the patient's Home."""
    params = {
        "api": "1",
        "destination": f"{home_lat:.6f},{home_lng:.6f}",
        "travelmode": travel_mode if travel_mode in {"walking", "driving", "transit"} else "walking",
    }
    if current_lat is not None and current_lng is not None:
        params["origin"] = f"{current_lat:.6f},{current_lng:.6f}"
    return f"https://www.google.com/maps/dir/?{urlencode(params)}"


def evaluate_geofence(
    home_lat: float,
    home_lng: float,
    safe_radius_m: float,
    current_lat: float,
    current_lng: float,
) -> dict[str, Any]:
    """Evaluates whether the patient is inside, near the boundary, or outside their Home Safe Zone."""
    h_lat, h_lng = validate_coordinates(home_lat, home_lng)
    c_lat, c_lng = validate_coordinates(current_lat, current_lng)
    radius = max(50.0, min(float(safe_radius_m), 25_000.0))

    dist_m = round(haversine_meters(h_lat, h_lng, c_lat, c_lng), 1)
    if dist_m > radius:
        status = "BREACH_OUTSIDE_ZONE"
        severity = "HIGH"
        breached = True
        msg = f"Safe-zone breach: Patient is {dist_m:.0f}m from Home (limit: {radius:.0f}m). Open Google Maps Route-Home or contact caregiver."
    elif dist_m >= radius * 0.8:
        status = "WARNING_NEAR_BOUNDARY"
        severity = "MEDIUM"
        breached = False
        msg = f"Near safe-zone edge: {dist_m:.0f}m from Home (limit: {radius:.0f}m). Recommend heading back toward Home."
    else:
        status = "SAFE"
        severity = "LOW"
        breached = False
        msg = f"Safe inside Home zone ({dist_m:.0f}m from Home; limit: {radius:.0f}m)."

    return {
        "status": status,
        "severity": severity,
        "breached": breached,
        "distance_m": dist_m,
        "safe_radius_m": radius,
        "current_lat": c_lat,
        "current_lng": c_lng,
        "home_lat": h_lat,
        "home_lng": h_lng,
        "google_maps_route_url": build_google_maps_route_url(h_lat, h_lng, c_lat, c_lng, "walking"),
        "google_maps_home_pin_url": f"https://www.google.com/maps/search/?api=1&query={h_lat:.6f},{h_lng:.6f}",
        "message": msg,
    }
