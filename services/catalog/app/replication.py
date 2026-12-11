"""Internal REST endpoints for Catalog replica synchronization."""

import logging
import sqlite3

from flask import Blueprint, current_app, jsonify, request


replication_bp = Blueprint("replication", __name__)

logger = logging.getLogger("catalog")


@replication_bp.get("/internal/snapshot")
def get_snapshot():
    """Export the current catalog from the primary."""

    if current_app.config["REPLICA_ROLE"] != "primary":
        return jsonify({
            "error": "not_primary"
        }), 403

    repository = current_app.extensions[
        "catalog_repository"
    ]

    books = repository.get_all_books()

    logger.info(
        "Primary snapshot exported: %d books",
        len(books),
    )

    return jsonify({
        "books": books
    }), 200


@replication_bp.post("/internal/snapshot")
def apply_snapshot():
    """Apply a primary snapshot to the backup database."""

    if current_app.config["REPLICA_ROLE"] != "backup":
        return jsonify({
            "error": "not_backup"
        }), 403

    data = request.get_json(silent=True)

    if (
        not isinstance(data, dict)
        or not isinstance(data.get("books"), list)
    ):
        return jsonify({
            "error": "invalid_snapshot"
        }), 400

    repository = current_app.extensions[
        "catalog_repository"
    ]

    try:
        repository.replace_all_books(data["books"])

    except (KeyError, TypeError, ValueError, sqlite3.IntegrityError):
        return jsonify({
            "error": "invalid_snapshot"
        }), 400

    except sqlite3.Error:
        logger.exception("Snapshot database failure")

        return jsonify({
            "error": "database_error"
        }), 500

    logger.info(
        "Backup synchronized: %d books",
        len(data["books"]),
    )

    return jsonify({
        "status": "synchronized",
        "book_count": len(data["books"]),
    }), 200