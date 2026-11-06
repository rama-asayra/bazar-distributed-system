import logging

import requests

from ..config import CATALOG_URL, CATALOG_TIMEOUT

log = logging.getLogger(__name__)


class CatalogError(Exception):
    """Base class for all problems when talking to the Catalog."""


class ItemNotFound(CatalogError):
    """The Catalog says this book does not exist (HTTP 404)."""


class OutOfStock(CatalogError):
    """The Catalog refused to decrement because stock is too low (HTTP 409)."""


class CatalogUnavailable(CatalogError):
    """The Catalog is down, too slow, or returned something unexpected."""


def get_item(item_id: int) -> dict:
    """Ask the Catalog for a book's details.

    Returns e.g. {"title": "RPCs for Noobs", "quantity": 5, "price": 50}.
    """
    url = f"{CATALOG_URL}/info/{item_id}"
    try:
        resp = requests.get(url, timeout=CATALOG_TIMEOUT)
    except requests.RequestException as exc:
        log.error("Catalog unreachable (GET %s): %s", url, exc)
        raise CatalogUnavailable(str(exc)) from exc

    if resp.status_code == 404:
        raise ItemNotFound(f"item {item_id} not found")
    if resp.status_code != 200:
        raise CatalogUnavailable(f"unexpected status {resp.status_code}")
    return resp.json()


def decrement_stock(item_id: int) -> dict:
    """Ask the Catalog to reduce the stock of a book by one."""
    url = f"{CATALOG_URL}/update/{item_id}"
    try:
        resp = requests.put(url, json={"quantity_delta": -1}, timeout=CATALOG_TIMEOUT)
    except requests.RequestException as exc:
        log.error("Catalog unreachable (PUT %s): %s", url, exc)
        raise CatalogUnavailable(str(exc)) from exc

    if resp.status_code == 404:
        raise ItemNotFound(f"item {item_id} not found")
    if resp.status_code == 409:
        raise OutOfStock(f"item {item_id} is out of stock")
    if resp.status_code != 200:
        raise CatalogUnavailable(f"unexpected status {resp.status_code}")
    return resp.json()