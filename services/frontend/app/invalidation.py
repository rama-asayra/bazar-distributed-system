"""Internal endpoints for server-push cache invalidation."""

from flask import (
    Blueprint,
    current_app,
    jsonify,
    request,
)


invalidation_bp = Blueprint(
    "invalidation",
    __name__,
)


def get_book_id():
    """Validate the received book identifier."""

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return None

    book_id = data.get("book_id")

    if type(book_id) is not int or book_id <= 0:
        return None

    return book_id


@invalidation_bp.post("/internal/cache/invalidate")
def invalidate_book():
    """Invalidate cached data before a Catalog write."""

    book_id = get_book_id()

    if book_id is None:
        return jsonify({
            "error": "invalid_book_id"
        }), 400

    cache = current_app.extensions["book_cache"]

    cache.begin_update(book_id)

    current_app.logger.info(
        "CACHE INVALIDATED: Book %d",
        book_id,
    )

    return jsonify({
        "status": "invalidated",
        "book_id": book_id,
    }), 200


@invalidation_bp.post("/internal/cache/release")
def release_book():
    """Release the book after synchronization."""

    book_id = get_book_id()

    if book_id is None:
        return jsonify({
            "error": "invalid_book_id"
        }), 400

    cache = current_app.extensions["book_cache"]

    cache.end_update(book_id)

    current_app.logger.info(
        "CACHE RELEASED: Book %d",
        book_id,
    )

    return jsonify({
        "status": "released",
        "book_id": book_id,
    }), 200