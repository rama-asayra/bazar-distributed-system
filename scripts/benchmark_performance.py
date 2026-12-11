"""Measure query and purchase response times."""

import argparse
import csv
import statistics
import time

from collections import Counter
from pathlib import Path

import requests


FRONTEND_URL = "http://localhost:5000"
CATALOG_URL = "http://localhost:5001"

RESULTS_DIR = Path("docs/performance")

QUERY_BOOK_ID = 1
PURCHASE_BOOK_ID = 6

TIMEOUT = 60


def measure_request(method, url):

    start = time.perf_counter()

    response = requests.request(
        method,
        url,
        timeout=TIMEOUT,
    )

    elapsed_ms = (
        time.perf_counter() - start
    ) * 1000

    return response, elapsed_ms


def benchmark_queries(count, mode):

    results = []

    for i in range(count):

        response, elapsed = measure_request(
            "GET",
            f"{FRONTEND_URL}/info/{QUERY_BOOK_ID}",
        )

        response.raise_for_status()

        cache_status = response.headers.get(
            "X-Cache", "UNKNOWN"
        )

        expected = (
            {"HIT", "MISS"}
            if mode == "enabled"
            else {"DISABLED"}
        )

        if cache_status not in expected:
            raise RuntimeError(
                f"Unexpected cache mode: {cache_status}"
            )

        results.append({
            "operation": "lookup",
            "cache_mode": mode,
            "request_number": i + 1,
            "status_code": response.status_code,
            "cache_status": cache_status,
            "latency_ms": round(elapsed, 4),
        })

    return results


def benchmark_purchases(count, mode):

    results = []

    # Ensure enough stock before measuring.
    response = requests.get(
        f"{CATALOG_URL}/info/{PURCHASE_BOOK_ID}",
        timeout=TIMEOUT,
    )

    response.raise_for_status()

    quantity = response.json()["quantity"]

    if quantity < count:

        raise RuntimeError(
            f"Insufficient stock: {quantity}. "
            f"Required: {count}."
        )

    for i in range(count):

        # Populate or access the lookup cache
        # before each purchase.
        lookup = requests.get(
            f"{FRONTEND_URL}/info/{PURCHASE_BOOK_ID}",
            timeout=TIMEOUT,
        )

        lookup.raise_for_status()

        response, elapsed = measure_request(
            "POST",
            f"{FRONTEND_URL}/purchase/{PURCHASE_BOOK_ID}",
        )

        if response.status_code != 201:

            raise RuntimeError(
                f"Purchase failed: "
                f"{response.status_code} "
                f"{response.text}"
            )

        results.append({
            "operation": "purchase",
            "cache_mode": mode,
            "request_number": i + 1,
            "status_code": response.status_code,
            "cache_status": "N/A",
            "latency_ms": round(elapsed, 4),
        })

    return results


def print_summary(results):

    latencies = [
        row["latency_ms"]
        for row in results
    ]

    print("=" * 50)

    print("Operation:", results[0]["operation"])
    print("Cache mode:", results[0]["cache_mode"])
    print("Requests:", len(results))

    print(
        "Average:",
        round(statistics.mean(latencies), 4),
        "ms",
    )

    print(
        "Minimum:",
        round(min(latencies), 4),
        "ms",
    )

    print(
        "Maximum:",
        round(max(latencies), 4),
        "ms",
    )

    statuses = Counter(
        row["cache_status"]
        for row in results
    )

    print("Cache statuses:", dict(statuses))

    if results[0]["operation"] == "lookup":

        hit_ratio = (
            statuses["HIT"] / len(results)
        ) * 100

        print(
            "Cache hit ratio:",
            round(hit_ratio, 2),
            "%",
        )


def save_results(results):

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    mode = results[0]["cache_mode"]

    path = (
        RESULTS_DIR
        / f"benchmark_{mode}.csv"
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
                "cache_mode",
                "request_number",
                "status_code",
                "cache_status",
                "latency_ms",
            ],
        )

        writer.writeheader()
        writer.writerows(results)

    print("Results saved to:", path)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--mode",
        choices=["enabled", "disabled"],
        required=True,
    )

    parser.add_argument(
        "--queries",
        type=int,
        default=100,
    )

    parser.add_argument(
        "--purchases",
        type=int,
        default=20,
    )

    args = parser.parse_args()

    if args.queries <= 0 or args.purchases <= 0:
        parser.error("Request counts must be positive.")

    query_results = benchmark_queries(
        args.queries,
        args.mode,
    )

    purchase_results = benchmark_purchases(
        args.purchases,
        args.mode,
    )

    print_summary(query_results)
    print_summary(purchase_results)

    save_results(
        query_results + purchase_results
    )


if __name__ == "__main__":
    main()