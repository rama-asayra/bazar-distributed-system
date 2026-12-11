"""REST API routes for the Frontend service.

The Frontend acts as an API gateway, forwarding user requests
to the Catalog and Order microservices.
"""

from flask import Blueprint, jsonify, current_app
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


@frontend_bp.route(
    "/info/<int:item_id>",
    methods=["GET"],
)
def get_book(item_id):
    """Retrieve consistent book information."""

    cache_enabled = current_app.config["CACHE_ENABLED"]
    cache = current_app.extensions["book_cache"]

    blocked, cached_book, version = (
        cache.begin_lookup(item_id)
    )

    if blocked:
        return jsonify({
            "error": "book_update_in_progress"
        }), 503

    if cache_enabled and cached_book is not None:

        current_app.logger.info(
            "CACHE HIT: Book %d",
            item_id,
        )

        response = jsonify(cached_book)
        response.headers["X-Cache"] = "HIT"

        return response, 200

    if cache_enabled:
        current_app.logger.info(
            "CACHE MISS: Book %d",
            item_id,
        )

    try:
        book = catalog_client.get_book(item_id)

        accepted = cache.finish_lookup(
            item_id,
            book,
            version,
            store=cache_enabled,
        )

        if not accepted:
            current_app.logger.warning(
                "Lookup invalidated during request: Book %d",
                item_id,
            )

            return jsonify({
                "error": "book_update_in_progress"
            }), 503

        response = jsonify(book)

        response.headers["X-Cache"] = (
            "MISS" if cache_enabled else "DISABLED"
        )

        return response, 200

    except catalog_client.BookNotFound as exc:
        return jsonify({
            "error": str(exc)
        }), 404

    except catalog_client.CatalogUnavailable as exc:
        return jsonify({
            "error": str(exc)
        }), 503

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

    return jsonify({
        "status": "ok",
        "service": "frontend",
    }), 200