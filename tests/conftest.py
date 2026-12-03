import os

import pytest

from members_map import create_app, db

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://localhost/members_map_test"
)


@pytest.fixture
def app():
    app = create_app(
        {
            "TESTING": True,
            "DATABASE_URL": TEST_DATABASE_URL,
            "SECRET_KEY": "test",
            "ADMIN_PASSWORD": None,
        }
    )
    with app.app_context():
        db.init_db()
        conn = db.get_db()
        conn.execute("TRUNCATE data RESTART IDENTITY")
        conn.commit()
    return app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def add_pin(app):
    def _add(
        location="Berlin, Germany",
        lat=52.5,
        lng=13.4,
        nickname=None,
        country=None,
    ):
        with app.app_context():
            db.add_pin(db.Pin(location, lat, lng, nickname, country))

    return _add
