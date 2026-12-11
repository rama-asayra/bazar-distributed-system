"""Internal REST endpoints for Catalog replica synchronization."""

import logging
import sqlite3

from flask import Blueprint, current_app, jsonify, request

from .replication_client import (
    ReplicationError,
    send_snapshot,
)

from .write_coordinator import (
    write_lock,
    release_pending_cache_entries,
)

from .cache_client import CacheInvalidationError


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

    except (
        KeyError,
        TypeError,
        ValueError,
        sqlite3.IntegrityError,
    ):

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


@replication_bp.post("/internal/sync")
def synchronize_backup():
    """Synchronize the backup and recover pending cache entries."""

    if current_app.config["REPLICA_ROLE"] != "primary":
        return jsonify({
            "error": "not_primary"
        }), 403

    with write_lock:

        repository = current_app.extensions[
            "catalog_repository"
        ]

        peer_url = current_app.config["PEER_URL"]

        timeout = current_app.config[
            "REPLICATION_TIMEOUT"
        ]

        logger.info(
            "Synchronizing backup replica: %s",
            peer_url,
        )

        # Step 1: Synchronize the backup database.
        try:

            books = repository.get_all_books()

            result = send_snapshot(
                peer_url,
                books,
                timeout,
            )

        except (
            ReplicationError,
            sqlite3.Error,
        ) as exc:

            current_app.extensions[
                "replication_failed"
            ] = True

            logger.error(
                "Synchronization failed: %s",
                exc,
            )

            return jsonify({
                "error": "replication_failed",
                "message": str(exc),
            }), 503

        logger.info(
            "Backup acknowledged synchronization: %d books",
            result["book_count"],
        )

        # Step 2: Release pending cache entries only
        # after successful replica synchronization.
        try:

            release_pending_cache_entries()

        except CacheInvalidationError as exc:

            current_app.extensions[
                "replication_failed"
            ] = True

            logger.error(
                "Cache recovery failed: %s",
                exc,
            )

            return jsonify({
                "error": "cache_release_failed",
                "message": str(exc),
            }), 503

        # Step 3: Allow new writes only after both
        # replication and cache recovery succeed.
        current_app.extensions[
            "replication_failed"
        ] = False

        logger.info(
            "Catalog recovery completed successfully"
        )

        return jsonify({
            "status": "synchronized",
            "book_count": result["book_count"],
            "peer": peer_url,
        }), 200