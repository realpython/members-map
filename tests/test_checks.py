import pytest

from members_map import checks, db, geo


def pin(id, location="Berlin", nickname=None, country="Germany"):
    return db.Pin(location, 52.5, 13.4, nickname, country, id=id)


def test_clean_pins_are_not_flagged():
    assert checks.flag_pins([pin(1), pin(2, location="Lima")]) == {}


def test_pin_outside_any_country_is_flagged():
    flags = checks.flag_pins(
        [pin(1, country=""), pin(2, location="Lima", country=None)]
    )

    assert flags == {1: [checks.NOT_IN_COUNTRY]}


def test_duplicates_keep_the_oldest_pin_unflagged():
    flags = checks.flag_pins(
        [
            pin(3, location="berlin ", nickname="Ada"),
            pin(1, location="Berlin", nickname="Ada"),
            pin(2, location="Berlin", nickname="Bob"),
        ]
    )

    assert flags == {3: [checks.DUPLICATE]}


@pytest.mark.parametrize(
    ("location", "nickname"),
    [
        ("Berlin", "https://spam.example"),
        ("Berlin", "visit www.example"),
        ("buy-pills.com", None),
    ],
)
def test_links_are_flagged(location, nickname):
    flags = checks.flag_pins([pin(1, location=location, nickname=nickname)])

    assert flags == {1: [checks.LINK]}


@pytest.fixture
def no_sleep(monkeypatch):
    monkeypatch.setattr(checks, "NOMINATIM_DELAY", 0)


def place(country):
    return geo.Place("x", country, 0.0, 0.0)


def test_check_pins_command(app, add_pin, monkeypatch, no_sleep):
    add_pin(location="Berlin, Germany")
    add_pin(location="Atlantis", lat=30.0, lng=-40.0)
    add_pin(location="Old Name", lat=-33.9, lng=151.2)
    add_pin(location="Checked", country="Peru")
    places = {"Berlin, Germany": place("Germany")}
    monkeypatch.setattr(geo, "geocode", lambda loc: places.get(loc))
    monkeypatch.setattr(
        geo,
        "reverse",
        lambda lat, lng: place("Australia") if lat < 0 else None,
    )

    result = app.test_cli_runner().invoke(args=["check-pins"])

    assert result.exit_code == 0, result.output
    assert "Checking 3 pins" in result.output
    assert "'Atlantis': not in a country" in result.output
    with app.app_context():
        countries = {p.location: p.country for p in db.all_pins()}
    assert countries == {
        "Berlin, Germany": "Germany",
        "Atlantis": "",
        "Old Name": "Australia",
        "Checked": "Peru",
    }


def test_check_pins_stops_when_nominatim_is_down(
    app, add_pin, monkeypatch, no_sleep
):
    add_pin()

    def down(location):
        raise geo.GeocodingUnavailable

    monkeypatch.setattr(geo, "geocode", down)

    result = app.test_cli_runner().invoke(args=["check-pins"])

    assert result.exit_code == 1
    assert "Run this again later" in result.output
    with app.app_context():
        assert db.all_pins()[0].country is None
