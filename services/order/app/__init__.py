"""Flask application factory for the Order service."""

import logging

from flask import Flask

from . import repository


def create_app() -> Flask:
    """Build and configure the Order service Flask app."""

    app = Flask(__name__)

    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s [ORDER] "
            "%(levelname)s %(message)s"
        ),
    )

    repository.init_db()

    from .routes import bp
    from .replication import replication_bp

    app.register_blueprint(bp)
    app.register_blueprint(replication_bp)

    return app