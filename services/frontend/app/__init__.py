"""Flask application factory for the Frontend service."""

import logging

from flask import Flask

from app import config
from app.cache import BookCache
from app.routes import frontend_bp


def create_app(test_config=None):
    """Create and configure the Frontend Flask application."""

    app = Flask(__name__)

    app.config["CACHE_ENABLED"] = config.CACHE_ENABLED

    if test_config is not None:
        app.config.update(test_config)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    # Initialize the in-memory cache.
    app.extensions["book_cache"] = BookCache()

    # Register Frontend REST API routes.
    app.register_blueprint(frontend_bp)

    app.logger.info(
        "Frontend service initialized successfully"
    )

    return app