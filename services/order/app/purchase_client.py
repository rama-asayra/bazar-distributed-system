"""Forward purchase requests from backup to primary."""

import requests


class PurchaseForwardingError(Exception):
    """Raised when purchase forwarding fails."""


def forward_purchase(primary_url, item_id, timeout=15):

    if not primary_url:
        raise PurchaseForwardingError(
            "Order primary URL is not configured."
        )

    url = (
        f"{primary_url.rstrip('/')}/purchase/{item_id}"
    )

    try:
        response = requests.post(
            url,
            timeout=timeout,
        )

    except requests.RequestException as exc:
        raise PurchaseForwardingError(
            "Order primary is unavailable "
            "or purchase outcome is unknown."
        ) from exc

    try:
        result = response.json()

    except ValueError as exc:
        raise PurchaseForwardingError(
            "Invalid response from Order primary."
        ) from exc

    return result, response.status_code