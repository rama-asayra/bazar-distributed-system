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


def configure_logging(level):
    """Configure consistent console logging for the Catalog service."""
    logger = logging.getLogger("catalog")
    logger.setLevel(level)

    # Add the console handler only once to prevent duplicate log messages
    # when multiple application instances are created during testing.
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

    Args:
        test_config:
            Optional configuration values that override the default Catalog
            configuration. This is primarily used by automated API tests.

    Returns:
        Flask: The configured Catalog service application.
    """
    app = Flask(__name__)
    app.config.from_object(Config)

    # Allow automated tests to replace settings such as the database path
    # without modifying the normal service configuration.
    if test_config:
        app.config.update(test_config)

    # Configure service-specific logging before processing requests.
    configure_logging(app.config["LOG_LEVEL"])

    # Initialize the Catalog repository using the configured SQLite database.
    # The repository itself does not keep a shared database connection;
    # each operation opens its own short-lived SQLite connection.
    repository = CatalogRepository(app.config["DATABASE_PATH"])
    repository.init_db()

    # Make the configured repository available to the REST API routes.
    app.extensions["catalog_repository"] = repository

    # Register all Catalog REST API endpoints.
    app.register_blueprint(catalog_bp)

    logging.getLogger("catalog").info(
        "Catalog service ready (database: %s)",
        app.config["DATABASE_PATH"],
    )

    return app