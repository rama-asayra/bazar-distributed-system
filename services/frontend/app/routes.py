
"""REST API routes for the Frontend service.

The Frontend acts as an API gateway, forwarding user requests
to the Catalog and Order microservices.
"""

from flask import Blueprint, jsonify

from app.clients import catalog_client, order_client


frontend_bp = Blueprint("frontend", __name__)


@frontend_bp.route("/search/<path:topic>", methods=["GET"])
def search_books(topic):
    """Search for books by topic through the Catalog service."""

    try:
        books = catalog_client.search_books(topic)
        return jsonify(books), 200

    except catalog_client.BookNotFound as exc:
        return jsonify({"error": str(exc)}), 404

    except catalog_client.CatalogUnavailable as exc:
        return jsonify({"error": str(exc)}), 503


@frontend_bp.route("/info/<int:item_id>", methods=["GET"])
def get_book(item_id):
    """Retrieve book information from the Catalog service."""

    try:
        book = catalog_client.get_book(item_id)
        return jsonify(book), 200

    except catalog_client.BookNotFound as exc:
        return jsonify({"error": str(exc)}), 404

    except catalog_client.CatalogUnavailable as exc:
        return jsonify({"error": str(exc)}), 503


@frontend_bp.route("/purchase/<int:item_id>", methods=["POST"])
def purchase_book(item_id):
    """Forward a purchase request to the Order service."""

    try:
        result = order_client.purchase_book(item_id)
        return jsonify(result), 201

    except order_client.BookNotFound as exc:
        return jsonify({"error": str(exc)}), 404

    except order_client.OutOfStock as exc:
        return jsonify({"error": str(exc)}), 409

    except order_client.OrderUnavailable as exc:
        return jsonify({"error": str(exc)}), 503


@frontend_bp.route("/health", methods=["GET"])
def health():
    """Return the Frontend service health status."""

    return jsonify({"status": "ok", "service": "frontend"}), 200
