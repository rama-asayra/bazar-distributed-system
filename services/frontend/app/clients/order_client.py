
"""HTTP client for communicating with the Order service."""

import requests

from app import config
import logging
from app.load_balancer import RoundRobinLoadBalancer

logger = logging.getLogger(__name__)

order_balancer = RoundRobinLoadBalancer(
    config.ORDER_URLS
)

class OrderClientError(Exception):
    """Base exception for Order communication errors."""


class BookNotFound(OrderClientError):
    """Raised when the requested book does not exist."""


class OutOfStock(OrderClientError):
    """Raised when the requested book is out of stock."""


class OrderUnavailable(OrderClientError):
    """Raised when the Order service is unavailable or fails."""


def _handle_response(response):
    """Validate and return a successful Order response."""

    if response.status_code == 404:
        raise BookNotFound("Book not found")

    if response.status_code == 409:
        raise OutOfStock("Book is out of stock")

    if not response.ok:
        raise OrderUnavailable(
            f"Order returned HTTP {response.status_code}"
        )

    try:
        return response.json()
    except ValueError as exc:
        raise OrderUnavailable(
            "Invalid JSON response from Order"
        ) from exc


def purchase_book(item_id):
    """Purchase a book through a selected Order replica."""
    replica_url = order_balancer.next_url()

    logger.info(
        "Purchase request routed to %s", replica_url
    )

    try:
        response = requests.post(
            f"{replica_url}/purchase/{item_id}",
            timeout=config.REQUEST_TIMEOUT,
        )
    except requests.RequestException as exc:
        raise OrderUnavailable(
            "Order service is unavailable"
        ) from exc

    return _handle_response(response)
    