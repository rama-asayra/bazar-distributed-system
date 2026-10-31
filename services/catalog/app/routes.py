"""REST API routes for the Catalog service.

This module defines the HTTP endpoints exposed by the Catalog service.
Each route validates request input, delegates data access to the repository,
returns JSON responses, and records meaningful service activity in the logs.
"""

import logging

from flask import Blueprint, current_app, jsonify, request
from .repository import InsufficientStock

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

# ---------------------------------------------------------------------------
# Book Info API
# ---------------------------------------------------------------------------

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

# ---------------------------------------------------------------------------
# Price Update API
# ---------------------------------------------------------------------------

@catalog_bp.put("/update/price/<int:item_id>")
def update_book_price(item_id):
    """Update the price of a specific catalog book.

    The request body must contain a non-negative numeric ``price`` value.
    A successful request updates the persistent catalog and returns the
    book's current title, quantity, and updated price.

    If the requested book does not exist, the endpoint returns HTTP 404.
    Invalid or missing price values return HTTP 400.
    """
    repository = current_app.extensions["catalog_repository"]

    logger.info("Price update request received for item ID: %d", item_id)

    # Read the JSON request body. Using silent=True prevents Flask from
    # generating its own error response when the body is missing or invalid.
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

    # A valid price must be numeric and non-negative. bool is explicitly
    # rejected because Python considers bool a subclass of int.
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

    # Retrieve the current book so the previous price can be included in
    # the service log after a successful update.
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

# ---------------------------------------------------------------------------
# Stock Increase API
# ---------------------------------------------------------------------------

@catalog_bp.put("/update/stock/increase/<int:item_id>")
def increase_book_stock(item_id):
    """Increase the available stock of a specific catalog book.

    The request body must contain a positive integer ``amount`` value.
    A successful request increases the book quantity in persistent storage
    and returns the book's current title, updated quantity, and price.

    If the requested book does not exist, the endpoint returns HTTP 404.
    Invalid or missing amount values return HTTP 400.
    """
    repository = current_app.extensions["catalog_repository"]

    logger.info("Stock increase request received for item ID: %d", item_id)

    # Read the JSON request body. Using silent=True allows this route to
    # return a consistent JSON error when the body is missing or malformed.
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

    # Stock represents a number of book copies, so the increase amount must
    # be a positive integer. bool is rejected explicitly because Python
    # considers bool a subclass of int.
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

    # Verify that the requested catalog item exists before attempting the
    # stock update so the API can return a clear 404 response.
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

# ---------------------------------------------------------------------------
# Stock Decrease API
# ---------------------------------------------------------------------------

@catalog_bp.put("/update/stock/decrease/<int:item_id>")
def decrease_book_stock(item_id):
    """Decrease the available stock of a specific catalog book.

    The request body must contain a positive integer ``amount`` value.
    A successful request atomically decreases the book quantity in persistent
    storage and returns the book's current title, updated quantity, and price.

    If the requested book does not exist, the endpoint returns HTTP 404.
    Invalid or missing amount values return HTTP 400. If the requested amount
    exceeds the available stock, the endpoint returns HTTP 409.
    """
    repository = current_app.extensions["catalog_repository"]

    logger.info("Stock decrease request received for item ID: %d", item_id)

    # Read the JSON request body. Using silent=True allows this route to
    # return a consistent JSON error when the body is missing or malformed.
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

    # Stock represents a number of book copies, so the decrease amount must
    # be a positive integer. bool is rejected explicitly because Python
    # considers bool a subclass of int.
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
        # The repository performs the availability check and decrement in
        # one atomic SQL UPDATE so concurrent requests cannot oversell stock.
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
