
"""Flask application factory for the Frontend service."""

import logging

from flask import Flask

from app.routes import frontend_bp


def create_app():
    """Create and configure the Frontend Flask application."""

    app = Flask(__name__)

    # Configure application logging.
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
    )

    # Register Frontend REST API routes.
    app.register_blueprint(frontend_bp)

    app.logger.info("Frontend service initialized successfully")

    return app
