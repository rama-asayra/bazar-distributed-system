import logging
import sqlite3

from flask import Blueprint, jsonify

from . import config, repository
from . import purchase_coordinator as coordinator

from .clients import catalog_client as catalog
from .clients.catalog_client import (
    CatalogUnavailable,
    ItemNotFound,
    OutOfStock,
)

from .models import Order

from .purchase_client import (
    PurchaseForwardingError,
    forward_purchase,
)

from .replication_client import (
    ReplicationError,
    send_snapshot,
)


log = logging.getLogger(__name__)
bp = Blueprint("orders", __name__)

_purchase_lock = coordinator.purchase_lock


@bp.post("/purchase/<int:item_id>")
def purchase(item_id: int):
    """Buy one copy and synchronize Order replicas."""

    # Backup forwards purchases to the primary.
    if config.REPLICA_ROLE == "backup":

        log.info(
            "Forwarding purchase of item %s to primary",
            item_id,
        )

        try:
            result, status = forward_purchase(
                config.PEER_URL,
                item_id,
                config.PURCHASE_FORWARD_TIMEOUT,
            )

        except PurchaseForwardingError as exc:

            log.error(
                "Purchase forwarding failed: %s",
                exc,
            )

            return jsonify({
                "error": "purchase_forwarding_failed",
                "message": str(exc),
            }), 503

        return jsonify(result), status

    # Primary serializes all purchase operations.
    with _purchase_lock:

        log.info(
            "Purchase lock acquired for item %s",
            item_id,
        )

        try:

            # Prevent new purchases if replication failed.
            if (
                config.SYNCHRONOUS_REPLICATION
                and coordinator.replication_failed
            ):
                return jsonify({
                    "error": "recovery_required",
                    "message": (
                        "Order replicas must be synchronized "
                        "before accepting new purchases."
                    ),
                }), 503

            # Step 1: Check and decrease stock.
            try:

                item = catalog.get_item(item_id)

                if item["quantity"] <= 0:
                    return jsonify({
                        "error": "Item is out of stock"
                    }), 409

                catalog.decrement_stock(item_id)

            except ItemNotFound:
                return jsonify({
                    "error": "Item not found"
                }), 404

            except OutOfStock:
                return jsonify({
                    "error": "Item is out of stock"
                }), 409

            except CatalogUnavailable:
                return jsonify({
                    "error": "Catalog service unavailable"
                }), 503

            # Step 2: Save order at the primary.
            try:

                order = repository.add_order(
                    Order(
                        item_id=item_id,
                        title=item["title"],
                    )
                )

            except sqlite3.Error:

                log.exception(
                    "Order record failed after stock decrement"
                )

                return jsonify({
                    "error": (
                        "Order could not be recorded; "
                        "stock may have changed"
                    )
                }), 500

            # Step 3: Synchronize backup.
            if config.SYNCHRONOUS_REPLICATION:

                try:

                    orders = repository.get_orders_snapshot()

                    log.info(
                        "Replicating %d orders to backup",
                        len(orders),
                    )

                    send_snapshot(
                        config.PEER_URL,
                        orders,
                        config.REPLICATION_TIMEOUT,
                    )

                except (ReplicationError, sqlite3.Error) as exc:

                    coordinator.replication_failed = True

                    log.error(
                        "Order replication failed: %s",
                        exc,
                    )

                    return jsonify({
                        "error": "replication_failed",
                        "message": (
                            "Purchase recorded at primary, "
                            "but backup synchronization "
                            "was not confirmed."
                        ),
                    }), 503

                log.info(
                    "Order backup acknowledged synchronization"
                )

            # Step 4: Return success only after acknowledgment.
            log.info(
                "bought book %s",
                item["title"],
            )

            return jsonify({
                "message": f"bought book {item['title']}",
                "order": order.to_dict(),
            }), 201

        finally:

            log.info(
                "Purchase lock releasing for item %s",
                item_id,
            )


@bp.get("/orders")
def list_orders():
    """Return the persisted order log."""

    try:
        orders = repository.get_all_orders()

    except sqlite3.Error:

        log.exception("Failed to read order log")

        return jsonify({
            "error": "Order log unavailable"
        }), 500

    return jsonify([
        order.to_dict()
        for order in orders
    ])