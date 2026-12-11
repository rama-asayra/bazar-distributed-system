"""Verify server-push cache consistency."""

import csv
import time

from pathlib import Path

import requests


FRONTEND = "http://localhost:5000"
CATALOG_PRIMARY = "http://localhost:5001"
CATALOG_BACKUP = "http://localhost:5003"

BOOK_ID = 5
TIMEOUT = 60

RESULTS = []


def timed_request(method, url, **kwargs):

    start = time.perf_counter()

    response = requests.request(
        method,
        url,
        timeout=TIMEOUT,
        **kwargs,
    )

    elapsed = (
        time.perf_counter() - start
    ) * 1000

    response.raise_for_status()

    return response, elapsed


def record(name, response, elapsed):

    row = {
        "operation": name,
        "status_code": response.status_code,
        "cache_status": response.headers.get(
            "X-Cache", "N/A"
        ),
        "latency_ms": round(elapsed, 4),
    }

    RESULTS.append(row)

    print(row)


def lookup(name, expected_cache=None):

    response, elapsed = timed_request(
        "GET",
        f"{FRONTEND}/info/{BOOK_ID}",
    )

    if expected_cache is not None:

        assert (
            response.headers.get("X-Cache")
            == expected_cache
        )

    record(name, response, elapsed)

    return response.json()


def verify_replicas(expected):

    primary = requests.get(
        f"{CATALOG_PRIMARY}/info/{BOOK_ID}",
        timeout=TIMEOUT,
    )

    backup = requests.get(
        f"{CATALOG_BACKUP}/info/{BOOK_ID}",
        timeout=TIMEOUT,
    )

    primary.raise_for_status()
    backup.raise_for_status()

    assert primary.json() == backup.json()
    assert primary.json() == expected


def test_price_update():

    before = lookup("initial_lookup")

    lookup("cached_lookup", "HIT")

    new_price = before["price"] + 5

    response, elapsed = timed_request(
        "PUT",
        f"{CATALOG_PRIMARY}/update/price/{BOOK_ID}",
        json={"price": new_price},
    )

    record(
        "price_update_with_invalidation",
        response,
        elapsed,
    )

    after = lookup(
        "lookup_after_price_update",
        "MISS",
    )

    assert after["price"] == new_price

    verify_replicas(after)

    lookup("price_cache_hit", "HIT")


def test_stock_update():

    before = lookup("stock_before_update")

    response, elapsed = timed_request(
        "PUT",
        f"{CATALOG_BACKUP}/update/stock/increase/{BOOK_ID}",
        json={"amount": 5},
    )

    record(
        "stock_update_with_invalidation",
        response,
        elapsed,
    )

    after = lookup(
        "lookup_after_stock_update",
        "MISS",
    )

    assert (
        after["quantity"]
        == before["quantity"] + 5
    )

    verify_replicas(after)

    lookup("stock_cache_hit", "HIT")


def test_purchase():

    before = lookup(
        "stock_before_purchase",
        "HIT",
    )

    assert before["quantity"] > 0

    response, elapsed = timed_request(
        "POST",
        f"{FRONTEND}/purchase/{BOOK_ID}",
    )

    assert response.status_code == 201

    record(
        "purchase_with_invalidation",
        response,
        elapsed,
    )

    after = lookup(
        "lookup_after_purchase",
        "MISS",
    )

    assert (
        after["quantity"]
        == before["quantity"] - 1
    )

    verify_replicas(after)

    lookup("purchase_cache_hit", "HIT")


def save_results():

    path = Path(
        "docs/performance/consistency_results.csv"
    )

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=[
                "operation",
                "status_code",
                "cache_status",
                "latency_ms",
            ],
        )

        writer.writeheader()
        writer.writerows(RESULTS)


def main():

    test_price_update()
    test_stock_update()
    test_purchase()

    save_results()

    print("=" * 50)
    print("ALL CACHE CONSISTENCY TESTS PASSED")


if __name__ == "__main__":
    main()