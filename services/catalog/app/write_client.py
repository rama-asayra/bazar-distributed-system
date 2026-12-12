"""HTTP client for forwarding writes to the primary replica."""

import requests


class WriteForwardingError(Exception):
    """Raised when forwarding a write to the primary fails."""


def forward_write(primary_url, endpoint, data, timeout=3):
    """Forward a write request to the primary replica."""

    if not primary_url:
        raise WriteForwardingError(
            "Primary replica URL is not configured"
        )

    url = f"{primary_url.rstrip('/')}{endpoint}"

    try:
        response = requests.put(
            url,
            json=data,
            timeout=timeout,
        )

    except requests.RequestException as exc:
        raise WriteForwardingError(
            "Primary replica is unavailable or the write outcome is unknown"
        ) from exc

    try:
        result = response.json()

    except ValueError as exc:
        raise WriteForwardingError(
            "Invalid primary response"
        ) from exc

    return result, response.status_code