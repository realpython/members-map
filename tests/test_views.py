import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from members_map import db, geo


@pytest.fixture
def geocode(monkeypatch):
    calls = []
    result = {"value": (49.28, -123.12)}

    def fake(location):
        calls.append(location)
        value = result["value"]
        if isinstance(value, Exception):
            raise value
        return value

    monkeypatch.setattr(geo, "geocode", fake)
    fake.calls = calls
    fake.result = result
    return fake


def pins_in_page(html: str) -> list[dict]:
    start = html.index('<script id="pins" type="application/json">')
    start = html.index(">", start) + 1
    end = html.index("</script>", start)
    return json.loads(html[start:end])


def test_index_renders_pins(client, add_pin):
    add_pin(nickname="Ada")
    add_pin(location="Lima, Peru", lat=-12.0, lng=-77.0)

    response = client.get("/")

    assert response.status_code == 200
    assert pins_in_page(response.text) == [
        {"lat": 52.5, "lng": 13.4, "name": "Ada"},
        {"lat": -12.0, "lng": -77.0, "name": None},
    ]
    assert '<form method="post"' in response.text


def test_nickname_cannot_break_out_of_json(client, add_pin):
    add_pin(nickname="</script><script>alert(1)</script>")

    response = client.get("/")

    assert "</script><script>alert(1)" not in response.text
    assert pins_in_page(response.text)[0]["name"] == (
        "</script><script>alert(1)</script>"
    )


def test_tiles_use_https_osm_without_subdomains(client):
    js = client.get("/static/map.js").text

    assert "https://tile.openstreetmap.org/{z}/{x}/{y}.png" in js
    assert "{s}" not in js


def test_static_urls_are_versioned_by_content(app, client):
    css = (Path(app.static_folder) / "style.css").read_bytes()
    version = hashlib.sha256(css).hexdigest()[:12]

    html = client.get("/").text

    assert f"/static/style.css?v={version}" in html
    assert "/static/vendor/leaflet.js?v=" in html


def test_referrer_policy_header_sends_origin(client):
    response = client.get("/")

    assert (
        response.headers["Referrer-Policy"]
        == "strict-origin-when-cross-origin"
    )


def test_add_location(app, client, geocode):
    response = client.post(
        "/",
        data={"location": " Vancouver, Canada ", "nickname": " Dan "},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert "Your location was added" in response.text
    assert geocode.calls == ["Vancouver, Canada"]
    with app.app_context():
        [pin] = db.all_pins()
    assert (pin.location, pin.latitude, pin.longitude, pin.nickname) == (
        "Vancouver, Canada",
        49.3,
        -123.1,
        "Dan",
    )


def test_add_location_without_nickname_stores_null(app, client, geocode):
    client.post("/", data={"location": "Oslo", "nickname": "  "})

    with app.app_context():
        assert db.all_pins()[0].nickname is None


def test_location_not_found(app, client, geocode):
    geocode.result["value"] = None

    response = client.post(
        "/", data={"location": "Nowhere"}, follow_redirects=True
    )

    assert "couldn&#39;t find that place" in response.text
    with app.app_context():
        assert db.all_pins() == []


def test_geocoder_down(app, client, geocode):
    geocode.result["value"] = geo.GeocodingUnavailable()

    response = client.post(
        "/", data={"location": "Oslo"}, follow_redirects=True
    )

    assert "try again in a few minutes" in response.text
    with app.app_context():
        assert db.all_pins() == []


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({"location": ""}, "Please enter a city and country"),
        ({"location": "x" * 201}, "That location is too long"),
        ({"location": "Oslo", "nickname": "n" * 51}, "at most 50"),
    ],
)
def test_invalid_input_is_rejected(client, geocode, data, message):
    response = client.post("/", data=data, follow_redirects=True)

    assert message in response.text
    assert geocode.calls == []


def test_page_shows_member_count(client, add_pin):
    for _ in range(3):
        add_pin()

    assert "3 Pythonistas on the map" in client.get("/").text


def test_typed_location_is_rounded(app, client, geocode):
    geocode.result["value"] = (49.2827291, -123.1207375)

    client.post("/", data={"location": "1 Main St, Vancouver"})

    with app.app_context():
        [pin] = db.all_pins()
    assert (pin.latitude, pin.longitude) == (49.3, -123.1)


@pytest.fixture
def place_name(monkeypatch):
    calls = []

    def fake(lat, lng):
        calls.append((lat, lng))
        return "Vancouver, Canada"

    monkeypatch.setattr(geo, "place_name", fake)
    fake.calls = calls
    return fake


def test_browser_location_is_rounded_and_named(
    app, client, geocode, place_name
):
    response = client.post(
        "/",
        data={"lat": "49.2827291", "lng": "-123.1207375", "nickname": "Dan"},
        follow_redirects=True,
    )

    assert "Your location was added" in response.text
    assert place_name.calls == [(49.2827291, -123.1207375)]
    assert geocode.calls == []
    with app.app_context():
        [pin] = db.all_pins()
    assert (pin.location, pin.latitude, pin.longitude, pin.nickname) == (
        "Vancouver, Canada",
        49.3,
        -123.1,
        "Dan",
    )


def test_browser_location_at_sea_is_rejected(app, client, monkeypatch):
    monkeypatch.setattr(geo, "place_name", lambda lat, lng: None)

    response = client.post(
        "/", data={"lat": "0.04", "lng": "-160.01"}, follow_redirects=True
    )

    assert "doesn&#39;t seem to be in a country" in response.text
    with app.app_context():
        assert db.all_pins() == []


@pytest.mark.parametrize(
    "coords",
    [
        {"lat": "91", "lng": "0"},
        {"lat": "0", "lng": "181"},
        {"lat": "nan", "lng": "0"},
        {"lat": "abc", "lng": "0"},
        {"lat": "10"},
    ],
)
def test_invalid_browser_coords_fall_back_to_typed_location(
    app, client, geocode, place_name, coords
):
    client.post("/", data={"location": "Oslo", **coords})

    assert place_name.calls == []
    assert geocode.calls == ["Oslo"]


def test_honeypot_submission_is_dropped(app, client, geocode):
    response = client.post(
        "/",
        data={"location": "Oslo", "website": "http://spam.example"},
        follow_redirects=True,
    )

    assert "Your location was added" in response.text
    assert geocode.calls == []
    with app.app_context():
        assert db.all_pins() == []


def test_fuzz_rounds_to_about_ten_km():
    assert geo.fuzz(52.5163, 13.3777) == (52.5, 13.4)


def test_browser_location_needs_the_geocoder(app, client, monkeypatch):
    def down(lat, lng):
        raise geo.GeocodingUnavailable

    monkeypatch.setattr(geo, "place_name", down)

    response = client.post(
        "/", data={"lat": "52.52", "lng": "13.38"}, follow_redirects=True
    )

    assert "try again in a few minutes" in response.text
    with app.app_context():
        assert db.all_pins() == []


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
def test_place_name(monkeypatch, address, expected):
    monkeypatch.setattr(geo, "_geolocator", lambda: FakeGeolocator(address))

    assert geo.place_name(49.3, -123.1) == expected


@pytest.mark.parametrize(
    ("address", "expected"),
    [
        ({"city": "Vancouver", "country": "Canada"}, (49.28, -123.12)),
        ({"ocean": "Atlantic Ocean"}, None),
        (None, None),
    ],
)
def test_geocode_requires_a_country(monkeypatch, address, expected):
    monkeypatch.setattr(geo, "_geolocator", lambda: FakeGeolocator(address))

    assert geo.geocode("somewhere") == expected


def test_privacy_explainer_is_on_the_page(client):
    html = client.get("/").text

    assert '<dialog id="privacy"' in html
    assert "How we handle your data" in html


def test_init_db_rounds_existing_pins(app):
    with app.app_context():
        conn = db.get_db()
        conn.execute(
            "INSERT INTO data (location, latitude, longitude, created)"
            " VALUES ('Old pin', 49.2827291, -123.1207375, now())"
        )
        conn.commit()

        db.init_db()

        [pin] = db.all_pins()
    assert (pin.latitude, pin.longitude) == pytest.approx((49.3, -123.1))
