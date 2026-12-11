"""REST API routes for the Catalog service.

This module defines the HTTP endpoints exposed by the Catalog service.
Each route validates request input, delegates data access to the repository,
returns JSON responses, and records meaningful service activity in the logs.
"""

import logging

from flask import Blueprint, current_app, jsonify, request
from .repository import InsufficientStock
from .write_client import (
    WriteForwardingError,
    forward_write,
)
from .write_coordinator import coordinated_write

# Catalog Blueprint

catalog_bp = Blueprint("catalog", __name__)

logger = logging.getLogger("catalog")

def forward_if_backup():
    """Forward write requests when this replica is a backup."""

    if current_app.config["REPLICA_ROLE"] != "backup":
        return None

    primary_url = current_app.config["PEER_URL"]

    timeout = current_app.config[
    "WRITE_FORWARD_TIMEOUT"
    ]

    data = request.get_json(silent=True)

    logger.info(
        "Forwarding write request to primary: %s",
        request.path,
    )

    try:
        result, status_code = forward_write(
            primary_url,
            request.path,
            data,
            timeout,
        )

    except WriteForwardingError as exc:
        logger.error(
            "Write forwarding failed: %s",
            exc,
        )

        return jsonify({
            "error": "write_forwarding_failed",
            "message": str(exc),
        }), 503

    logger.info(
        "Primary returned HTTP %d",
        status_code,
    )

    return jsonify(result), status_code


# Search API

@catalog_bp.get("/search/<path:topic>")
def search_books(topic):
    """Return catalog books that belong to the requested topic.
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

# Book Info API

@catalog_bp.get("/info/<int:item_id>")
def get_book_info(item_id):
    """Return detailed catalog information for a specific book.
    """
    repository = current_app.extensions["catalog_repository"]

    logger.info("Book info request received for item ID: %d", item_id)

    book = repository.get_book_by_id(item_id)

    if book is None:
        logger.warning("Book info request failed: item ID %d not found", item_id)

        return jsonify(
            {
                "error": "book_not_found",
                "message": f"Book with item ID {item_id} was not found.",
            }
        ), 404

    logger.info(
        "Book info request completed for item ID %d: %s",
        item_id,
        book.title,
    )

    return jsonify(book.to_info()), 200

# Price Update API

@catalog_bp.put("/update/price/<int:item_id>")
@coordinated_write
def update_book_price(item_id):
    """Update the price of a specific catalog book."""

    forwarded = forward_if_backup()

    if forwarded is not None:
        return forwarded

    repository = current_app.extensions[
        "catalog_repository"
    ]

    logger.info("Price update request received for item ID: %d", item_id)

    data = request.get_json(silent=True)

    if not isinstance(data, dict) or "price" not in data:
        logger.warning(
            "Price update rejected for item ID %d: missing price",
            item_id,
        )

        return jsonify(
            {
                "error": "invalid_request",
                "message": "Request body must contain a price.",
            }
        ), 400

    new_price = data["price"]

    if (
        not isinstance(new_price, (int, float))
        or isinstance(new_price, bool)
        or new_price < 0
    ):
        logger.warning(
            "Price update rejected for item ID %d: invalid price",
            item_id,
        )

        return jsonify(
            {
                "error": "invalid_price",
                "message": "Price must be a non-negative number.",
            }
        ), 400

    current_book = repository.get_book_by_id(item_id)

    if current_book is None:
        logger.warning(
            "Price update failed: item ID %d not found",
            item_id,
        )

        return jsonify(
            {
                "error": "book_not_found",
                "message": f"Book with item ID {item_id} was not found.",
            }
        ), 404

    updated_book = repository.update_price(item_id, new_price)

    logger.info(
        "Price updated for item ID %d: %.2f -> %.2f",
        item_id,
        current_book.price,
        updated_book.price,
    )

    return jsonify(updated_book.to_info()), 200

# Stock Increase API

@catalog_bp.put("/update/stock/increase/<int:item_id>")
@coordinated_write
def increase_book_stock(item_id):
    """Increase the available stock of a specific catalog book."""

    forwarded = forward_if_backup()

    if forwarded is not None:
        return forwarded

    repository = current_app.extensions[
        "catalog_repository"
    ]

    logger.info("Stock increase request received for item ID: %d", item_id)

    data = request.get_json(silent=True)

    if not isinstance(data, dict) or "amount" not in data:
        logger.warning(
            "Stock increase rejected for item ID %d: missing amount",
            item_id,
        )

        return jsonify(
            {
                "error": "invalid_request",
                "message": "Request body must contain an amount.",
            }
        ), 400

    amount = data["amount"]

    if (
        not isinstance(amount, int)
        or isinstance(amount, bool)
        or amount <= 0
    ):
        logger.warning(
            "Stock increase rejected for item ID %d: invalid amount",
            item_id,
        )

        return jsonify(
            {
                "error": "invalid_amount",
                "message": "Amount must be a positive integer.",
            }
        ), 400

    current_book = repository.get_book_by_id(item_id)

    if current_book is None:
        logger.warning(
            "Stock increase failed: item ID %d not found",
            item_id,
        )

        return jsonify(
            {
                "error": "book_not_found",
                "message": f"Book with item ID {item_id} was not found.",
            }
        ), 404

    updated_book = repository.increase_stock(item_id, amount)

    logger.info(
        "Stock increased for item ID %d: %d -> %d",
        item_id,
        current_book.quantity,
        updated_book.quantity,
    )

    return jsonify(updated_book.to_info()), 200

# Stock Decrease API

@catalog_bp.put("/update/stock/decrease/<int:item_id>")
@coordinated_write
def decrease_book_stock(item_id):
    """Decrease the available stock of a specific catalog book."""

    forwarded = forward_if_backup()

    if forwarded is not None:
        return forwarded

    repository = current_app.extensions[
        "catalog_repository"
    ]

    logger.info("Stock decrease request received for item ID: %d", item_id)

    data = request.get_json(silent=True)

    if not isinstance(data, dict) or "amount" not in data:
        logger.warning(
            "Stock decrease rejected for item ID %d: missing amount",
            item_id,
        )

        return jsonify(
            {
                "error": "invalid_request",
                "message": "Request body must contain an amount.",
            }
        ), 400

    amount = data["amount"]

    if (
        not isinstance(amount, int)
        or isinstance(amount, bool)
        or amount <= 0
    ):
        logger.warning(
            "Stock decrease rejected for item ID %d: invalid amount",
            item_id,
        )

        return jsonify(
            {
                "error": "invalid_amount",
                "message": "Amount must be a positive integer.",
            }
        ), 400

    current_book = repository.get_book_by_id(item_id)

    if current_book is None:
        logger.warning(
            "Stock decrease failed: item ID %d not found",
            item_id,
        )

        return jsonify(
            {
                "error": "book_not_found",
                "message": f"Book with item ID {item_id} was not found.",
            }
        ), 404

    try:
        updated_book = repository.decrease_stock(item_id, amount)

    except InsufficientStock:
        logger.warning(
            "Stock decrease failed for item ID %d: insufficient stock "
            "(available: %d, requested: %d)",
            item_id,
            current_book.quantity,
            amount,
        )

        return jsonify(
            {
                "error": "insufficient_stock",
                "message": f"Insufficient stock for item ID {item_id}.",
            }
        ), 409

    logger.info(
        "Stock decreased for item ID %d: %d -> %d",
        item_id,
        current_book.quantity,
        updated_book.quantity,
    )

    return jsonify(updated_book.to_info()), 200
