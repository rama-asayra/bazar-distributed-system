"""Flask application factory for the Frontend service."""

import logging

from flask import Flask

from app import config
from app.cache import BookCache
from app.routes import frontend_bp
from app.invalidation import invalidation_bp


def create_app(test_config=None):

    app = Flask(__name__)

    app.config["CACHE_ENABLED"] = config.CACHE_ENABLED

    if test_config is not None:
        app.config.update(test_config)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    app.extensions["book_cache"] = BookCache()

    app.register_blueprint(frontend_bp)
    app.register_blueprint(invalidation_bp)

    app.logger.info(
        "Frontend service initialized successfully"
    )

    return app