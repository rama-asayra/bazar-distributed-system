"""Application factory for the Catalog service.

This module creates and configures the Flask application, initializes the
Catalog database, configures service logging, and registers the Catalog
REST API routes.
"""

import logging
import sys

from flask import Flask

from .config import Config
from .repository import CatalogRepository
from .routes import catalog_bp
from .replication import replication_bp


def configure_logging(level):
    """Configure consistent console logging for the Catalog service."""
    logger = logging.getLogger("catalog")
    logger.setLevel(level)

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s [CATALOG] %(message)s",
                "%H:%M:%S",
            )
        )
        logger.addHandler(handler)
        logger.propagate = False


def create_app(test_config=None):
    """Create and configure the Catalog Flask application.
    """
    app = Flask(__name__)
    app.config.from_object(Config)

    if test_config:
        app.config.update(test_config)

    configure_logging(app.config["LOG_LEVEL"])

    repository = CatalogRepository(app.config["DATABASE_PATH"])
    repository.init_db()

    # Make the configured repository available to the REST API routes.
    app.extensions["catalog_repository"] = repository

    # Register all Catalog REST API endpoints.
    app.register_blueprint(catalog_bp)
    app.register_blueprint(replication_bp)

    logging.getLogger("catalog").info(
        "Catalog service ready (database: %s)",
        app.config["DATABASE_PATH"],
    )

    return app