"""Coordinate primary writes and synchronous replication."""

import logging

from functools import wraps
from threading import Lock

from flask import current_app, jsonify

from .replication_client import (
    ReplicationError,
    send_snapshot,
)


logger = logging.getLogger("catalog")

write_lock = Lock()


def coordinated_write(view_function):
    """Serialize primary writes and wait for backup acknowledgment."""

    @wraps(view_function)
    def wrapper(*args, **kwargs):

        # Backup requests are forwarded by the existing route.
        if current_app.config["REPLICA_ROLE"] != "primary":
            return view_function(*args, **kwargs)

        with write_lock:

            enabled = current_app.config[
                "SYNCHRONOUS_REPLICATION"
            ]

            if enabled:

                if current_app.extensions.get(
                    "replication_failed", False
                ):
                    return jsonify({
                        "error": "replication_recovery_required",
                        "message": (
                            "Synchronize the backup before "
                            "performing another write."
                        ),
                    }), 503

            logger.info("Primary write lock acquired")

            try:
                result = view_function(*args, **kwargs)

                response = current_app.make_response(
                    result
                )

                # Do not replicate rejected writes.
                if response.status_code != 200:
                    return response

                if not enabled:
                    return response

                repository = current_app.extensions[
                    "catalog_repository"
                ]

                books = repository.get_all_books()

                peer_url = current_app.config[
                    "PEER_URL"
                ]

                timeout = current_app.config[
                    "REPLICATION_TIMEOUT"
                ]

                try:
                    send_snapshot(
                        peer_url,
                        books,
                        timeout,
                    )

                except ReplicationError as exc:

                    current_app.extensions[
                        "replication_failed"
                    ] = True

                    logger.error(
                        "Write replication failed: %s",
                        exc,
                    )

                    return jsonify({
                        "error": "replication_failed",
                        "message": (
                            "The primary write was applied, "
                            "but backup synchronization "
                            "could not be confirmed."
                        ),
                    }), 503

                logger.info(
                    "Write replication acknowledged by backup"
                )

                return response

            finally:
                logger.info("Primary write lock released")

    return wrapper