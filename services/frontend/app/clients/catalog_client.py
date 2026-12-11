"""HTTP client for communicating with Catalog replicas."""

import logging
import requests

from app import config
from app.load_balancer import RoundRobinLoadBalancer


logger = logging.getLogger(__name__)

catalog_balancer = RoundRobinLoadBalancer(
    config.CATALOG_URLS
)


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
    """Search for books using a selected Catalog replica."""

    replica_url = catalog_balancer.next_url()

    logger.info(
        "Catalog search routed to %s", replica_url
    )

    try:
        response = requests.get(
            f"{replica_url}/search/{topic}",
            timeout=config.REQUEST_TIMEOUT,
        )

    except requests.RequestException as exc:
        raise CatalogUnavailable(
            "Catalog service is unavailable"
        ) from exc

    return _handle_response(response)


def get_book(item_id):
    """Retrieve book information from a selected Catalog replica."""

    replica_url = catalog_balancer.next_url()

    logger.info(
        "Catalog lookup routed to %s", replica_url
    )

    try:
        response = requests.get(
            f"{replica_url}/info/{item_id}",
            timeout=config.REQUEST_TIMEOUT,
        )

    except requests.RequestException as exc:
        raise CatalogUnavailable(
            "Catalog service is unavailable"
        ) from exc

    return _handle_response(response)