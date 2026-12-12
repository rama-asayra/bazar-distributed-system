"""Coordinate Catalog writes, replication and cache consistency."""

import logging
import sqlite3

from functools import wraps
from threading import Lock

from flask import current_app, jsonify, make_response

from .replication_client import (
    ReplicationError,
    send_snapshot,
)

from .cache_client import (
    CacheInvalidationError,
    invalidate_book,
    release_book,
)


logger = logging.getLogger("catalog")

write_lock = Lock()


def release_pending_cache_entries():

    pending = current_app.extensions.setdefault(
        "pending_cache_entries",
        set(),
    )

    for book_id in sorted(pending):

        release_book(
            current_app.config["FRONTEND_URL"],
            book_id,
            current_app.config["CACHE_TIMEOUT"],
        )

        pending.discard(book_id)


def coordinated_write(view):

    @wraps(view)
    def wrapper(*args, **kwargs):

        # Backup forwards writes to the primary.
        if (
            current_app.config["REPLICA_ROLE"]
            == "backup"
        ):
            return view(*args, **kwargs)

        with write_lock:

            logger.info("Catalog write lock acquired")

            try:

                replication_enabled = (
                    current_app.config.get(
                        "SYNCHRONOUS_REPLICATION",
                        False,
                    )
                )

                cache_enabled = (
                    current_app.config.get(
                        "CACHE_INVALIDATION_ENABLED",
                        False,
                    )
                )

                if current_app.extensions.get(
                    "replication_failed",
                    False,
                ) and (
                    replication_enabled or cache_enabled
                ):

                    return jsonify({
                        "error": "replication_recovery_required",
                        "message": (
                            "Catalog recovery is required "
                            "before accepting new writes."
                        ),
                    }), 503

                book_id = kwargs.get("item_id")

                pending = (
                    current_app.extensions.setdefault(
                        "pending_cache_entries",
                        set(),
                    )
                )

                # Step 1: Invalidate before writing.
                if cache_enabled:

                    if book_id is None:

                        return jsonify({
                            "error": "missing_book_id"
                        }), 500

                    # Track even uncertain invalidation outcomes.
                    pending.add(book_id)

                    try:

                        invalidate_book(
                            current_app.config[
                                "FRONTEND_URL"
                            ],
                            book_id,
                            current_app.config[
                                "CACHE_TIMEOUT"
                            ],
                        )

                    except CacheInvalidationError as exc:

                        current_app.extensions[
                            "replication_failed"
                        ] = True

                        logger.error(
                            "Cache invalidation failed: %s",
                            exc,
                        )

                        return jsonify({
                            "error": "cache_invalidation_failed",
                            "message": str(exc),
                        }), 503

                # Step 2: Execute local database write.
                try:

                    response = make_response(
                        view(*args, **kwargs)
                    )

                except Exception:

                    if cache_enabled:
                        current_app.extensions[
                            "replication_failed"
                        ] = True

                    raise

                # Step 3: Replicate successful writes.
                if (
                    response.status_code == 200
                    and replication_enabled
                ):

                    repository = (
                        current_app.extensions[
                            "catalog_repository"
                        ]
                    )

                    try:

                        books = repository.get_all_books()

                        send_snapshot(
                            current_app.config["PEER_URL"],
                            books,
                            current_app.config[
                                "REPLICATION_TIMEOUT"
                            ],
                        )

                    except (
                        ReplicationError,
                        sqlite3.Error,
                    ) as exc:

                        current_app.extensions[
                            "replication_failed"
                        ] = True

                        logger.error(
                            "Catalog replication failed: %s",
                            exc,
                        )

                        # Keep cache blocked until recovery.
                        return jsonify({
                            "error": "replication_failed",
                            "message": (
                                "Primary write applied, "
                                "but backup synchronization "
                                "was not confirmed."
                            ),
                        }), 503

                    logger.info(
                        "Backup acknowledged write"
                    )

                # Unexpected server errors require recovery.
                if (
                    cache_enabled
                    and response.status_code >= 500
                ):

                    current_app.extensions[
                        "replication_failed"
                    ] = True

                    return response

                # Step 4: Release cache after synchronization,
                # or after a rejected write that changed nothing.
                if cache_enabled:

                    try:

                        release_pending_cache_entries()

                    except CacheInvalidationError as exc:

                        current_app.extensions[
                            "replication_failed"
                        ] = True

                        logger.error(
                            "Cache release failed: %s",
                            exc,
                        )

                        return jsonify({
                            "error": "cache_release_failed",
                            "message": str(exc),
                        }), 503

                return response

            finally:

                logger.info(
                    "Catalog write lock releasing"
                )

    return wrapper