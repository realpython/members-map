from types import SimpleNamespace

import pytest

from members_map import geo


class FakeGeolocator:
    def __init__(self, address):
        self.address = address

    def _result(self):
        if self.address is None:
            return None
        return SimpleNamespace(
            raw={"address": self.address}, latitude=49.28, longitude=-123.12
        )

    def reverse(self, query, **kwargs):
        return self._result()

    def geocode(self, query, **kwargs):
        return self._result()


@pytest.mark.parametrize(
    ("address", "expected"),
    [
        ({"city": "Vancouver", "country": "Canada"}, "Vancouver, Canada"),
        ({"village": "Hallstatt", "country": "Austria"}, "Hallstatt, Austria"),
        ({"country": "Antarctica"}, "Antarctica"),
        ({"ocean": "Pacific Ocean"}, None),
        ({}, None),
        (None, None),
    ],
)
def test_reverse(monkeypatch, address, expected):
    monkeypatch.setattr(geo, "_geolocator", lambda: FakeGeolocator(address))

    place = geo.reverse(49.3, -123.1)

    assert (place.name if place else None) == expected


@pytest.mark.parametrize(
    ("address", "expected"),
    [
        (
            {"city": "Vancouver", "country": "Canada"},
            ("somewhere", "Canada", 49.28, -123.12),
        ),
        ({"ocean": "Atlantic Ocean"}, None),
        (None, None),
    ],
)
def test_geocode_requires_a_country(monkeypatch, address, expected):
    monkeypatch.setattr(geo, "_geolocator", lambda: FakeGeolocator(address))

    place = geo.geocode("somewhere")

    assert (
        (place.name, place.country, place.latitude, place.longitude)
        if place
        else None
    ) == expected


def test_fuzz_rounds_to_about_ten_km():
    assert geo.fuzz(52.5163, 13.3777) == (52.5, 13.4)
