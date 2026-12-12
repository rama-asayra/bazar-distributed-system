"""Internal REST endpoints for Order replica synchronization."""

import logging
import sqlite3

from flask import Blueprint, jsonify, request

from . import config, repository
from .replication_client import (
    ReplicationError,
    send_snapshot,
)
from . import purchase_coordinator as coordinator


replication_bp = Blueprint(
    "order_replication",
    __name__,
)

logger = logging.getLogger("order")


@replication_bp.get("/internal/snapshot")
def get_snapshot():
    """Export the primary Order database."""

    if config.REPLICA_ROLE != "primary":

        return jsonify({
            "error": "not_primary"
        }), 403

    orders = repository.get_orders_snapshot()

    logger.info(
        "Primary snapshot exported: %d orders",
        len(orders),
    )

    return jsonify({
        "orders": orders
    }), 200


@replication_bp.post("/internal/snapshot")
def apply_snapshot():
    """Apply the primary snapshot on the backup."""

    if config.REPLICA_ROLE != "backup":

        return jsonify({
            "error": "not_backup"
        }), 403

    data = request.get_json(silent=True)

    if (
        not isinstance(data, dict)
        or not isinstance(data.get("orders"), list)
    ):
        return jsonify({
            "error": "invalid_snapshot"
        }), 400

    try:

        repository.replace_all_orders(
            data["orders"]
        )

    except (
        KeyError,
        TypeError,
        ValueError,
        sqlite3.IntegrityError,
        sqlite3.ProgrammingError,
    ):

        return jsonify({
            "error": "invalid_snapshot"
        }), 400

    except sqlite3.Error:

        logger.exception(
            "Snapshot database failure"
        )

        return jsonify({
            "error": "database_error"
        }), 500

    logger.info(
        "Backup synchronized: %d orders",
        len(data["orders"]),
    )

    return jsonify({
        "status": "synchronized",
        "order_count": len(data["orders"]),
    }), 200

@replication_bp.post("/internal/sync")
def synchronize_backup():
    """Synchronize backup and recover replication."""

    if config.REPLICA_ROLE != "primary":

        return jsonify({
            "error": "not_primary"
        }), 403

    # Use the same lock as purchase operations.
    with coordinator.purchase_lock:

        try:

            orders = repository.get_orders_snapshot()

            peer_url = config.PEER_URL

            logger.info(
                "Synchronizing Order backup: %d orders",
                len(orders),
            )

            result = send_snapshot(
                peer_url,
                orders,
                config.REPLICATION_TIMEOUT,
            )

        except (ReplicationError, sqlite3.Error) as exc:

            coordinator.replication_failed = True

            logger.error(
                "Order synchronization failed: %s",
                exc,
            )

            return jsonify({
                "error": "replication_failed",
                "message": str(exc),
            }), 503

        # Allow purchases again after successful recovery.
        coordinator.replication_failed = False

        logger.info(
            "Order backup acknowledged synchronization"
        )

        return jsonify({
            "status": "synchronized",
            "order_count": result["order_count"],
            "peer": peer_url,
        }), 200