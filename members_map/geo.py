from dataclasses import dataclass

from geopy.exc import GeopyError
from geopy.geocoders import Nominatim

USER_AGENT = "realpython-members-map/2.0 (+https://members-map.realpython.com)"

# One decimal place is about 11 km: close enough to show the town, too
# coarse to point at anyone's home.
PRECISION = 1

TOWN_KEYS = ("city", "town", "village", "municipality", "county")


class GeocodingUnavailable(Exception):
    pass


def fuzz(lat: float, lng: float) -> tuple[float, float]:
    return round(lat, PRECISION), round(lng, PRECISION)


def _geolocator() -> Nominatim:
    return Nominatim(user_agent=USER_AGENT, timeout=5)


@dataclass(frozen=True)
class Place:
    name: str
    country: str
    latitude: float
    longitude: float


def _place(result, name: str | None = None) -> Place | None:
    """Turn a Nominatim result into a Place, or None if not in a country.

    Requiring a country keeps out oceans, seas and other places nobody
    lives, like "Atlantic Ocean".
    """
    address = result.raw.get("address", {}) if result else {}
    country = address.get("country")
    if not country:
        return None
    if name is None:
        town = next(
            (address[key] for key in TOWN_KEYS if key in address),
            None,
        )
        name = ", ".join(p for p in (town, country) if p)
    return Place(name, country, result.latitude, result.longitude)


def geocode(location: str) -> Place | None:
    """Look up a typed place. The Place keeps the typed text as its name."""
    try:
        result = _geolocator().geocode(
            location, addressdetails=True, language="en"
        )
    except GeopyError as err:
        raise GeocodingUnavailable from err
    return _place(result, name=location)


def reverse(lat: float, lng: float) -> Place | None:
    """Town-level Place, named like "Vancouver, Canada", for a coordinate."""
    try:
        result = _geolocator().reverse(
            (lat, lng), zoom=10, language="en", exactly_one=True
        )
    except GeopyError as err:
        raise GeocodingUnavailable from err
    return _place(result)
