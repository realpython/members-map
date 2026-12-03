import logging
import os
import secrets

from flask import Flask

from members_map import db, views

log = logging.getLogger(__name__)


def create_app(config: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_mapping(
        DATABASE_URL=os.environ.get("DATABASE_URL"),
        SECRET_KEY=os.environ.get("SECRET_KEY"),
        EXPORT_PASSWORD=os.environ.get("EXPORT_PASSWORD"),
    )
    if config:
        app.config.from_mapping(config)

    if not app.config["SECRET_KEY"]:
        log.warning("SECRET_KEY not set, using a random per-process key")
        app.config["SECRET_KEY"] = secrets.token_hex(32)

    logging.basicConfig(level=logging.INFO)
    db.init_app(app)
    app.register_blueprint(views.bp)

    @app.after_request
    def set_referrer_policy(response):
        # OpenStreetMap's tile servers refuse requests without a Referer
        response.headers.setdefault(
            "Referrer-Policy", "strict-origin-when-cross-origin"
        )
        return response

    return app
