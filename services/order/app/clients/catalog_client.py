import logging

import requests

from ..config import CATALOG_TIMEOUT, CATALOG_URL

log = logging.getLogger(__name__)


class CatalogError(Exception):
    """Base class for Catalog communication errors."""


class ItemNotFound(CatalogError):
    """The requested book does not exist."""


class OutOfStock(CatalogError):
    """Catalog cannot fulfill the requested stock decrease."""


class CatalogUnavailable(CatalogError):
    """Catalog is unreachable or returned an invalid response."""


def _json_object(response: requests.Response) -> dict:
    try:
        data = response.json()
    except ValueError as exc:
        raise CatalogUnavailable("Invalid JSON response from Catalog") from exc
    if not isinstance(data, dict):
        raise CatalogUnavailable("Unexpected JSON response from Catalog")
    return data


def get_item(item_id: int) -> dict:
    """Retrieve a book from the Catalog service."""
    url = f"{CATALOG_URL}/info/{item_id}"
    try:
        response = requests.get(url, timeout=CATALOG_TIMEOUT)
    except requests.RequestException as exc:
        log.error("Catalog GET failed (%s): %s", url, exc)
        raise CatalogUnavailable(str(exc)) from exc

    if response.status_code == 404:
        raise ItemNotFound(f"item {item_id} not found")
    if response.status_code != 200:
        raise CatalogUnavailable(f"Unexpected Catalog status: {response.status_code}")

    item = _json_object(response)
    if not isinstance(item.get("title"), str) or not isinstance(item.get("quantity"), int) or isinstance(item.get("quantity"), bool):
        raise CatalogUnavailable("Missing or invalid book fields from Catalog")
    return item


def decrement_stock(item_id: int) -> dict:
    """Decrease stock by one using the Catalog's atomic update API."""
    url = f"{CATALOG_URL}/update/stock/decrease/{item_id}"
    try:
        response = requests.put(url, json={"amount": 1}, timeout=CATALOG_TIMEOUT)
    except requests.RequestException as exc:
        log.error("Catalog PUT failed (%s): %s", url, exc)
        raise CatalogUnavailable(str(exc)) from exc

    if response.status_code == 404:
        raise ItemNotFound(f"item {item_id} not found")
    if response.status_code == 409:
        raise OutOfStock(f"item {item_id} is out of stock")
    if response.status_code != 200:
        raise CatalogUnavailable(f"Unexpected Catalog status: {response.status_code}")
    return _json_object(response)
