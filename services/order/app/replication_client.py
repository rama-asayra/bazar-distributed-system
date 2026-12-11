"""REST client for Order replica synchronization."""

import requests


class ReplicationError(Exception):
    """Raised when replica synchronization fails."""


def send_snapshot(peer_url, orders, timeout=3):
    """Send an Order snapshot and wait for acknowledgment."""

    if not peer_url:
        raise ReplicationError(
            "Backup URL is not configured."
        )

    url = (
        f"{peer_url.rstrip('/')}/internal/snapshot"
    )

    try:
        response = requests.post(
            url,
            json={"orders": orders},
            timeout=timeout,
        )

    except requests.RequestException as exc:
        raise ReplicationError(
            "Order backup is unavailable."
        ) from exc

    if response.status_code != 200:
        raise ReplicationError(
            f"Backup returned HTTP {response.status_code}."
        )

    try:
        result = response.json()

    except ValueError as exc:
        raise ReplicationError(
            "Invalid JSON response from backup."
        ) from exc

    if (
        not isinstance(result, dict)
        or result.get("status") != "synchronized"
        or result.get("order_count") != len(orders)
    ):
        raise ReplicationError(
            "Invalid synchronization acknowledgment."
        )

    return result