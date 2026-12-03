from dataclasses import dataclass
from datetime import UTC, datetime
from importlib.resources import files

import click
import psycopg
from flask import Flask, current_app, g
from psycopg.rows import class_row


@dataclass(frozen=True)
class Pin:
    location: str
    latitude: float
    longitude: float
    nickname: str | None


def get_db() -> psycopg.Connection:
    if "db" not in g:
        g.db = psycopg.connect(current_app.config["DATABASE_URL"])
    return g.db


def close_db(exc: BaseException | None = None) -> None:
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db() -> None:
    schema = files("members_map").joinpath("schema.sql").read_text()
    conn = get_db()
    conn.execute(schema)
    conn.commit()


def all_pins() -> list[Pin]:
    with get_db().cursor(row_factory=class_row(Pin)) as cur:
        return cur.execute(
            "SELECT location, latitude, longitude, nickname"
            " FROM data ORDER BY id"
        ).fetchall()


def add_pin(pin: Pin) -> None:
    conn = get_db()
    conn.execute(
        "INSERT INTO data (location, latitude, longitude, created, nickname)"
        " VALUES (%s, %s, %s, %s, %s)",
        (
            pin.location,
            pin.latitude,
            pin.longitude,
            datetime.now(UTC).replace(tzinfo=None),
            pin.nickname,
        ),
    )
    conn.commit()


@click.command("init-db")
def init_db_command() -> None:
    """Create the pins table if it doesn't exist."""
    init_db()
    click.echo("Database ready.")


def init_app(app: Flask) -> None:
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
