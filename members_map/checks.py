import re
import time
from collections.abc import Iterable

import click
from flask import Flask
from flask.cli import with_appcontext

from members_map import db, geo

NOT_IN_COUNTRY = "not in a country"
DUPLICATE = "duplicate"
LINK = "contains a link"
FLAGS = (NOT_IN_COUNTRY, DUPLICATE, LINK)

LINK_PATTERN = re.compile(
    r"https?://|www\.|\.(com|net|org|io|ru|xyz|info|biz)\b", re.IGNORECASE
)

# Nominatim allows at most one request per second
NOMINATIM_DELAY = 1.1


def flag_pins(pins: Iterable[db.Pin]) -> dict[int, list[str]]:
    """Reasons each pin looks wrong, keyed by pin id. Clean pins are left out.

    For duplicates, the oldest pin stays unflagged so deleting every
    flagged duplicate keeps one copy.
    """
    flags: dict[int, list[str]] = {}
    seen: set[tuple[str, str]] = set()
    for pin in sorted(pins, key=lambda p: p.id or 0):
        reasons = []
        if pin.country == "":
            reasons.append(NOT_IN_COUNTRY)
        key = (pin.location.strip().lower(), (pin.nickname or "").lower())
        if key in seen:
            reasons.append(DUPLICATE)
        seen.add(key)
        if LINK_PATTERN.search(f"{pin.location} {pin.nickname or ''}"):
            reasons.append(LINK)
        if reasons:
            flags[pin.id] = reasons
    return flags


def find_country(pin: db.Pin) -> str:
    """Country for a pin from its typed text, else its coordinates."""
    place = geo.geocode(pin.location)
    if place is None:
        time.sleep(NOMINATIM_DELAY)
        place = geo.reverse(pin.latitude, pin.longitude)
    return place.country if place else ""


@click.command("check-pins")
@with_appcontext
def check_pins_command() -> None:
    """Look up the country of every pin that hasn't been checked yet.

    Safe to stop and rerun: it continues with the pins still unchecked.
    """
    pins = db.unchecked_pins()
    click.echo(f"Checking {len(pins)} pins, about one per second.")
    for done, pin in enumerate(pins, 1):
        try:
            country = find_country(pin)
        except geo.GeocodingUnavailable:
            click.echo("Nominatim isn't answering. Run this again later.")
            raise SystemExit(1) from None
        db.set_country(pin.id, country)
        if not country:
            click.echo(f"  #{pin.id} {pin.location!r}: not in a country")
        if done % 50 == 0:
            click.echo(f"{done}/{len(pins)} checked")
        time.sleep(NOMINATIM_DELAY)
    click.echo("Done.")


def init_app(app: Flask) -> None:
    app.cli.add_command(check_pins_command)
