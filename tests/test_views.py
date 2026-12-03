import base64
import hashlib
import json
from pathlib import Path

import pytest

from members_map import db, views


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

    monkeypatch.setattr(views, "geocode", fake)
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
        assert db.all_pins() == [
            db.Pin("Vancouver, Canada", 49.28, -123.12, "Dan")
        ]


def test_add_location_without_nickname_stores_null(app, client, geocode):
    client.post("/", data={"location": "Oslo", "nickname": "  "})

    with app.app_context():
        assert db.all_pins()[0].nickname is None


def test_location_not_found(app, client, geocode):
    geocode.result["value"] = None

    response = client.post(
        "/", data={"location": "Nowhere"}, follow_redirects=True
    )

    assert "Location not found" in response.text
    with app.app_context():
        assert db.all_pins() == []


def test_geocoder_down(app, client, geocode):
    geocode.result["value"] = views.GeocodingUnavailable()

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


def test_export_is_hidden_without_password(client):
    assert client.get("/export/json").status_code == 404


def auth_header(password: str) -> dict:
    token = base64.b64encode(f"export:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def test_export_requires_password(app, client):
    app.config["EXPORT_PASSWORD"] = "s3cret"

    assert client.get("/export/json").status_code == 401
    assert (
        client.get("/export/json", headers=auth_header("wrong")).status_code
        == 401
    )


def test_export_json(app, client, add_pin):
    app.config["EXPORT_PASSWORD"] = "s3cret"
    add_pin(nickname="Ada")

    response = client.get("/export/json", headers=auth_header("s3cret"))

    assert response.status_code == 200
    assert "attachment" in response.headers["Content-Disposition"]
    assert response.get_json() == [
        ["location", "latitude", "longitude", "nickname"],
        [["Berlin, Germany", 52.5, 13.4, "Ada"]],
    ]
