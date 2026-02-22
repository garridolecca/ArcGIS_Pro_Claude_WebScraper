"""
geocoder.py
Enriches location dicts that have an address but no lat/lon by calling
the ArcGIS Online World Geocoding Service via the ArcGIS Python API.
Falls back to Nominatim (OpenStreetMap) if the ArcGIS call fails.
"""

import time
import requests

# arcgis package ships with ArcGIS Pro — import lazily so the module
# can still be imported (and tested) without ArcGIS Pro installed.
try:
    from arcgis.gis import GIS
    from arcgis.geocoding import geocode as _arcgis_geocode
    _ARCGIS_AVAILABLE = True
except ImportError:
    _ARCGIS_AVAILABLE = False

_NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
_NOMINATIM_UA  = "WebScraperGeoTool/1.0 (ArcGIS Pro Python Toolbox)"


def _nominatim_geocode(address: str) -> tuple[float, float] | None:
    """Try Nominatim geocoding. Returns (lat, lon) or None."""
    try:
        params = {"q": address, "format": "json", "limit": 1}
        headers = {"User-Agent": _NOMINATIM_UA}
        resp = requests.get(_NOMINATIM_URL, params=params, headers=headers, timeout=10)
        resp.raise_for_status()
        results = resp.json()
        if results:
            return float(results[0]["lat"]), float(results[0]["lon"])
    except Exception:
        pass
    return None


def _arcgis_geocode_address(address: str, gis) -> tuple[float, float] | None:
    """Try ArcGIS Online geocoding. Returns (lat, lon) or None."""
    try:
        results = _arcgis_geocode(address, out_sr=4326, as_featureset=False)
        if results:
            loc = results[0]["location"]
            return loc["y"], loc["x"]
    except Exception:
        pass
    return None


def enrich_locations(locations: list[dict], progress_callback=None) -> list[dict]:
    """
    For each location missing lat/lon, attempt geocoding.
    Tries ArcGIS Online first (if available + signed in), then Nominatim.

    progress_callback: optional callable(message: str) for status updates.
    """
    gis = None
    if _ARCGIS_AVAILABLE:
        try:
            gis = GIS("pro")  # Uses the signed-in ArcGIS Pro account
        except Exception:
            gis = None

    total = sum(
        1 for loc in locations
        if loc.get("lat") is None or loc.get("lon") is None
    )
    done = 0

    for loc in locations:
        if loc.get("lat") is not None and loc.get("lon") is not None:
            continue

        address = loc.get("address") or loc.get("name") or ""
        if not address:
            continue

        done += 1
        if progress_callback:
            progress_callback(f"Geocoding {done}/{total}: {address[:60]}")

        coords = None

        # 1. Try ArcGIS Online
        if gis is not None and _ARCGIS_AVAILABLE:
            coords = _arcgis_geocode_address(address, gis)

        # 2. Fallback: Nominatim
        if coords is None:
            coords = _nominatim_geocode(address)
            time.sleep(1.1)  # Nominatim rate limit: 1 req/s
        else:
            time.sleep(0.2)  # Light delay for ArcGIS Online

        if coords:
            loc["lat"], loc["lon"] = coords[0], coords[1]

    return locations
