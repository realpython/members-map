import hmac
import json
import logging

from flask import (
    Blueprint,
    Response,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from geopy.exc import GeopyError
from geopy.geocoders import Nominatim

from members_map import db

log = logging.getLogger(__name__)
bp = Blueprint("map", __name__)

MAX_LOCATION_LENGTH = 200
MAX_NICKNAME_LENGTH = 50
GEOCODER_USER_AGENT = (
    "realpython-members-map/2.0 (+https://members-map.realpython.com)"
)


class GeocodingUnavailable(Exception):
    pass


def geocode(location: str) -> tuple[float, float] | None:
    geolocator = Nominatim(user_agent=GEOCODER_USER_AGENT, timeout=5)
    try:
        result = geolocator.geocode(location)
    except GeopyError as err:
        raise GeocodingUnavailable from err
    if result is None:
        return None
    return result.latitude, result.longitude


def pins_for_map() -> list[dict]:
    return [
        {"lat": p.latitude, "lng": p.longitude, "name": p.nickname}
        for p in db.all_pins()
    ]


@bp.get("/")
def index():
    return render_template("index.html", pins=pins_for_map())


@bp.post("/")
def add_location():
    location = request.form.get("location", "").strip()
    nickname = request.form.get("nickname", "").strip() or None

    if not location:
        flash("Please enter a city and country.", "error")
    elif len(location) > MAX_LOCATION_LENGTH:
        flash("That location is too long.", "error")
    elif nickname and len(nickname) > MAX_NICKNAME_LENGTH:
        flash(
            f"Nicknames can be at most {MAX_NICKNAME_LENGTH} characters.",
            "error",
        )
    else:
        try:
            coords = geocode(location)
        except GeocodingUnavailable:
            log.exception("Geocoding failed for %r", location)
            flash(
                "We couldn't look up locations right now. Please try again "
                "in a few minutes.",
                "error",
            )
        else:
            if coords is None:
                flash("Location not found, please try again.", "error")
            else:
                lat, lng = coords
                db.add_pin(db.Pin(location, lat, lng, nickname))
                log.info("New location: %r (%s, %s)", location, lat, lng)
                flash("Your location was added to the map.", "success")
    return redirect(url_for("map.index"))


def _export_authorized() -> bool:
    password = current_app.config["EXPORT_PASSWORD"]
    if not password:
        abort(404)
    auth = request.authorization
    return auth is not None and hmac.compare_digest(
        (auth.password or "").encode(), password.encode()
    )


@bp.get("/export/json")
def export_json():
    if not _export_authorized():
        return Response(
            "Authentication required",
            401,
            {"WWW-Authenticate": 'Basic realm="members-map export"'},
        )
    headers = ["location", "latitude", "longitude", "nickname"]
    rows = [
        [p.location, p.latitude, p.longitude, p.nickname]
        for p in db.all_pins()
    ]
    return Response(
        json.dumps([headers, rows], indent=4, ensure_ascii=True),
        mimetype="application/json",
        headers={"Content-Disposition": "attachment; filename=export.json"},
    )
