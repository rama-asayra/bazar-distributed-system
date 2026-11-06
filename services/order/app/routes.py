import logging
import threading

from flask import Blueprint, jsonify

from . import repository
from .clients import catalog_client as catalog
from .clients.catalog_client import (
    CatalogUnavailable,
    ItemNotFound,
    OutOfStock,
)
from .models import Order

log = logging.getLogger(__name__)
bp = Blueprint("orders", __name__)

# Protects the "check stock -> decrement -> record" sequence so two
# simultaneous purchases of the last copy cannot both succeed.
# Note: this lock works inside ONE process only (see design doc).
_purchase_lock = threading.Lock()


@bp.post("/purchase/<int:item_id>")
def purchase(item_id: int):
    """Buy one copy of a book."""
    with _purchase_lock:
        try:
            # 1. Ask the Catalog if the book exists and is in stock.
            item = catalog.get_item(item_id)
            if item["quantity"] <= 0:
                log.warning("Purchase failed, out of stock: item %s", item_id)
                return jsonify({"error": "Item is out of stock"}), 409

            # 2. Ask the Catalog to decrement the stock by one.
            catalog.decrement_stock(item_id)

        except ItemNotFound:
            log.warning("Purchase failed, item %s not found", item_id)
            return jsonify({"error": "Item not found"}), 404
        except OutOfStock:
            log.warning("Purchase failed, out of stock: item %s", item_id)
            return jsonify({"error": "Item is out of stock"}), 409
        except CatalogUnavailable:
            log.error("Purchase failed, Catalog unavailable (item %s)", item_id)
            return jsonify({"error": "Catalog service unavailable"}), 503

        # 3. Record the successful order on disk.
        order = repository.add_order(Order(item_id=item_id, title=item["title"]))

    # Required output message.
    log.info("bought book %s", item["title"])
    return jsonify({"message": f"bought book {item['title']}", "order": order.to_dict()}), 201


@bp.get("/orders")
def list_orders():
    """Return the full order log (useful for testing)."""
    orders = repository.get_all_orders()
    return jsonify([o.to_dict() for o in orders])