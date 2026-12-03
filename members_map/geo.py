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


def _country(result) -> str | None:
    return result.raw.get("address", {}).get("country") if result else None


def geocode(location: str) -> tuple[float, float] | None:
    """Coordinates for a typed place, or None if it isn't in a country.

    Requiring a country keeps out oceans, seas and other places nobody
    lives, like "Atlantic Ocean".
    """
    try:
        result = _geolocator().geocode(location, addressdetails=True)
    except GeopyError as err:
        raise GeocodingUnavailable from err
    if not _country(result):
        return None
    return result.latitude, result.longitude


def place_name(lat: float, lng: float) -> str | None:
    """Town-level name like "Vancouver, Canada" for a coordinate.

    None if the coordinate isn't in a country, for example out at sea.
    """
    try:
        result = _geolocator().reverse(
            (lat, lng), zoom=10, language="en", exactly_one=True
        )
    except GeopyError as err:
        raise GeocodingUnavailable from err
    if not _country(result):
        return None
    address = result.raw["address"]
    town = next(
        (
            address[key]
            for key in ("city", "town", "village", "municipality", "county")
            if key in address
        ),
        None,
    )
    return ", ".join(p for p in (town, address["country"]) if p)
