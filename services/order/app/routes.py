import logging
import sqlite3
import threading

from flask import Blueprint, jsonify

from . import repository
from .clients import catalog_client as catalog
from .clients.catalog_client import CatalogUnavailable, ItemNotFound, OutOfStock
from .models import Order

log = logging.getLogger(__name__)
bp = Blueprint("orders", __name__)

# Serializes purchases within this Order process. The Catalog's atomic SQL
# stock decrement remains the cross-request stock safety mechanism.
_purchase_lock = threading.Lock()


@bp.post("/purchase/<int:item_id>")
def purchase(item_id: int):
    """Buy one copy of a book and record the successful purchase."""
    with _purchase_lock:
        try:
            item = catalog.get_item(item_id)
            if item["quantity"] <= 0:
                log.warning("Purchase failed: item %s out of stock", item_id)
                return jsonify({"error": "Item is out of stock"}), 409
            catalog.decrement_stock(item_id)
        except ItemNotFound:
            log.warning("Purchase failed: item %s not found", item_id)
            return jsonify({"error": "Item not found"}), 404
        except OutOfStock:
            log.warning("Purchase failed: item %s out of stock", item_id)
            return jsonify({"error": "Item is out of stock"}), 409
        except CatalogUnavailable:
            log.error("Purchase failed: Catalog unavailable for item %s", item_id)
            return jsonify({"error": "Catalog service unavailable"}), 503

        try:
            order = repository.add_order(Order(item_id=item_id, title=item["title"]))
        except sqlite3.Error:
            # Stock may already have been decreased; do not retry automatically.
            log.exception("Order record failed after stock decrement for item %s", item_id)
            return jsonify({"error": "Order could not be recorded; stock may have changed"}), 500

    log.info("bought book %s", item["title"])
    return jsonify({"message": f"bought book {item['title']}", "order": order.to_dict()}), 201


@bp.get("/orders")
def list_orders():
    """Return the persisted order log."""
    try:
        orders = repository.get_all_orders()
    except sqlite3.Error:
        log.exception("Failed to read order log")
        return jsonify({"error": "Order log unavailable"}), 500
    return jsonify([order.to_dict() for order in orders])
