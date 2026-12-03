from geopy.exc import GeopyError
from geopy.geocoders import Nominatim

USER_AGENT = "realpython-members-map/2.0 (+https://members-map.realpython.com)"

# One decimal place is about 11 km: close enough to show the town, too
# coarse to point at anyone's home.
PRECISION = 1


class GeocodingUnavailable(Exception):
    pass


def fuzz(lat: float, lng: float) -> tuple[float, float]:
    return round(lat, PRECISION), round(lng, PRECISION)


def _geolocator() -> Nominatim:
    return Nominatim(user_agent=USER_AGENT, timeout=5)


def geocode(location: str) -> tuple[float, float] | None:
    try:
        result = _geolocator().geocode(location)
    except GeopyError as err:
        raise GeocodingUnavailable from err
    if result is None:
        return None
    return result.latitude, result.longitude


def place_name(lat: float, lng: float) -> str | None:
    """Town-level name like "Vancouver, Canada" for a coordinate."""
    try:
        result = _geolocator().reverse(
            (lat, lng), zoom=10, language="en", exactly_one=True
        )
    except GeopyError as err:
        raise GeocodingUnavailable from err
    if result is None:
        return None
    address = result.raw.get("address", {})
    town = next(
        (
            address[key]
            for key in ("city", "town", "village", "municipality", "county")
            if key in address
        ),
        None,
    )
    parts = [p for p in (town, address.get("country")) if p]
    return ", ".join(parts) or None
