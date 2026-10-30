"""REST API routes for the Catalog service.

This module defines the HTTP endpoints exposed by the Catalog service.
Each route validates request input, delegates data access to the repository,
returns JSON responses, and records meaningful service activity in the logs.
"""

import logging

from flask import Blueprint, current_app, jsonify


# ---------------------------------------------------------------------------
# Catalog Blueprint
# ---------------------------------------------------------------------------

catalog_bp = Blueprint("catalog", __name__)

logger = logging.getLogger("catalog")


# ---------------------------------------------------------------------------
# Search API
# ---------------------------------------------------------------------------

@catalog_bp.get("/search/<path:topic>")
def search_books(topic):
    """Return catalog books that belong to the requested topic.

    The search is case-insensitive at the repository layer. A successful
    request returns a JSON array containing only the item ID and title of
    each matching book. If no books match the topic, an empty array is
    returned with HTTP status 200.
    """
    repository = current_app.extensions["catalog_repository"]

    logger.info("Search request received for topic: %s", topic)

    books = repository.get_books_by_topic(topic)
    results = [book.to_summary() for book in books]

    logger.info(
        "Search completed for topic '%s' with %d result(s)",
        topic,
        len(results),
    )

    return jsonify(results), 200