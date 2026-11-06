
"""HTTP client for communicating with the Catalog service."""

import requests

from app import config


class CatalogClientError(Exception):
    """Base exception for Catalog communication errors."""


class BookNotFound(CatalogClientError):
    """Raised when the requested book does not exist."""


class CatalogUnavailable(CatalogClientError):
    """Raised when the Catalog service cannot be reached or fails."""


def _handle_response(response):
    """Validate and return a successful Catalog response."""

    if response.status_code == 404:
        raise BookNotFound("Book not found")

    if not response.ok:
        raise CatalogUnavailable(
            f"Catalog returned HTTP {response.status_code}"
        )

    try:
        return response.json()
    except ValueError as exc:
        raise CatalogUnavailable(
            "Invalid JSON response from Catalog"
        ) from exc


def search_books(topic):
    """Search for books by topic using the Catalog API."""

    try:
        response = requests.get(
            f"{config.CATALOG_URL}/search/{topic}",
            timeout=config.REQUEST_TIMEOUT,
        )
    except requests.RequestException as exc:
        raise CatalogUnavailable(
            "Catalog service is unavailable"
        ) from exc

    return _handle_response(response)


def get_book(item_id):
    """Retrieve information about a book by its ID."""

    try:
        response = requests.get(
            f"{config.CATALOG_URL}/info/{item_id}",
            timeout=config.REQUEST_TIMEOUT,
        )
    except requests.RequestException as exc:
        raise CatalogUnavailable(
            "Catalog service is unavailable"
        ) from exc

    return _handle_response(response)
