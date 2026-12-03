import logging

from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from members_map import db, forms, geo

log = logging.getLogger(__name__)
bp = Blueprint("map", __name__)

NOT_ON_LAND = (
    "That spot doesn't seem to be in a country. Please type your city instead."
)


def pins_for_map(pins: list[db.Pin]) -> list[dict]:
    return [
        {"lat": p.latitude, "lng": p.longitude, "name": p.nickname}
        for p in pins
    ]


@bp.get("/")
def index():
    pins = db.all_pins()
    return render_template("index.html", pins=pins_for_map(pins))


def _browser_coords() -> tuple[float, float] | None:
    try:
        lat = float(request.form["lat"])
        lng = float(request.form["lng"])
    except KeyError, ValueError:
        return None
    # Also rejects nan and inf, which fail every comparison
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return None
    return lat, lng


def _resolve(location: str) -> geo.Place | str:
    """Return the Place for the submitted form, or an error message."""
    coords = _browser_coords()
    if coords:
        # Name the place before fuzzing: rounding a coastal town to 10 km
        # can land out at sea
        return geo.reverse(*coords) or NOT_ON_LAND
    if not location:
        return "Please enter a city and country."
    return geo.geocode(location) or (
        "We couldn't find that place. Please enter a city and country, "
        "like Vancouver, Canada."
    )


@bp.post("/")
def add_location():
    if request.form.get("website"):
        # Honeypot field, hidden from people: only bots fill it in
        log.info("Ignored a submission that filled in the honeypot")
        flash("Your location was added to the map.", "success")
        return redirect(url_for("map.index"))

    location = forms.clean_text(request.form.get("location"))
    nickname = forms.clean_text(request.form.get("nickname")) or None

    if error := forms.validation_error(location, nickname):
        flash(error, "error")
        return redirect(url_for("map.index"))

    try:
        result = _resolve(location)
    except geo.GeocodingUnavailable:
        log.exception("Geocoding failed for %r", location)
        flash(
            "We couldn't look up locations right now. Please try again "
            "in a few minutes.",
            "error",
        )
        return redirect(url_for("map.index"))

    if isinstance(result, str):
        flash(result, "error")
    else:
        lat, lng = geo.fuzz(result.latitude, result.longitude)
        db.add_pin(db.Pin(result.name, lat, lng, nickname, result.country))
        log.info("New location: %r (%s, %s)", result.name, lat, lng)
        flash("Your location was added to the map.", "success")
    return redirect(url_for("map.index"))
