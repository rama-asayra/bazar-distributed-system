"""HTTP client for Catalog replica synchronization."""

import requests


class ReplicationError(Exception):
    """Raised when replica synchronization fails."""


def send_snapshot(peer_url, books, timeout=3):
    """Send the current catalog to the backup replica."""

    if not peer_url:
        raise ReplicationError(
            "Backup replica URL is not configured"
        )

    try:
        response = requests.post(
            f"{peer_url.rstrip('/')}/internal/snapshot",
            json={"books": books},
            timeout=timeout,
        )

    except requests.RequestException as exc:
        raise ReplicationError(
            "Backup replica is unavailable"
        ) from exc

    if response.status_code != 200:
        raise ReplicationError(
            f"Backup returned HTTP {response.status_code}"
        )

    try:
        result = response.json()

    except ValueError as exc:
        raise ReplicationError(
            "Invalid backup response"
        ) from exc

    if (
        not isinstance(result, dict)
        or result.get("status") != "synchronized"
        or result.get("book_count") != len(books)
    ):
        raise ReplicationError(
            "Invalid synchronization acknowledgment"
        )

    return result