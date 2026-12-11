"""REST client for server-push cache invalidation."""

import logging
import time

import requests


logger = logging.getLogger("catalog")


class CacheInvalidationError(Exception):
    """Raised when cache coordination fails."""


def _send_cache_request(
    frontend_url,
    endpoint,
    book_id,
    expected_status,
    timeout,
):

    if not frontend_url:
        raise CacheInvalidationError(
            "Frontend URL is not configured."
        )

    url = (
        f"{frontend_url.rstrip('/')}"
        f"/internal/cache/{endpoint}"
    )

    start = time.perf_counter()

    try:

        response = requests.post(
            url,
            json={"book_id": book_id},
            timeout=timeout,
        )

    except requests.RequestException as exc:

        raise CacheInvalidationError(
            "Frontend cache is unavailable."
        ) from exc

    elapsed_ms = (
        time.perf_counter() - start
    ) * 1000

    if response.status_code != 200:

        raise CacheInvalidationError(
            f"Cache {endpoint} failed: "
            f"HTTP {response.status_code}"
        )

    try:

        result = response.json()

    except ValueError as exc:

        raise CacheInvalidationError(
            "Invalid cache response."
        ) from exc

    if (
        not isinstance(result, dict)
        or result.get("status") != expected_status
        or result.get("book_id") != book_id
    ):

        raise CacheInvalidationError(
            "Invalid cache acknowledgment."
        )

    logger.info(
        "CACHE_METRIC operation=%s "
        "book_id=%s latency_ms=%.4f",
        endpoint,
        book_id,
        elapsed_ms,
    )

    return result


def invalidate_book(
    frontend_url,
    book_id,
    timeout=3,
):
    """Invalidate a book before database writes."""

    return _send_cache_request(
        frontend_url,
        "invalidate",
        book_id,
        "invalidated",
        timeout,
    )


def release_book(
    frontend_url,
    book_id,
    timeout=3,
):
    """Allow fresh lookups after synchronization."""

    return _send_cache_request(
        frontend_url,
        "release",
        book_id,
        "released",
        timeout,
    )