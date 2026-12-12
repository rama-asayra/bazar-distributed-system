"""Test concurrent writes across Catalog replicas."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from collections import Counter

import requests


PRIMARY_URL = "http://localhost:5001"
BACKUP_URL = "http://localhost:5003"

BOOK_ID = 2
TOTAL_REQUESTS = 10

barrier = Barrier(TOTAL_REQUESTS)


def decrease_stock(request_id):

    if request_id % 2 == 0:
        url = PRIMARY_URL
        replica = "Primary"
    else:
        url = BACKUP_URL
        replica = "Backup"

    barrier.wait(timeout=10)

    response = requests.put(
        f"{url}/update/stock/decrease/{BOOK_ID}",
        json={"amount": 1},
        timeout=30,
    )

    return {
        "request": request_id,
        "replica": replica,
        "status": response.status_code,
    }


def get_book(url):
    response = requests.get(
        f"{url}/info/{BOOK_ID}",
        timeout=5,
    )

    response.raise_for_status()

    return response.json()


def main():

    primary_before = get_book(PRIMARY_URL)
    backup_before = get_book(BACKUP_URL)

    assert primary_before == backup_before
    assert primary_before["quantity"] == 4

    print("Initial stock:", primary_before["quantity"])

    print("\nStarting concurrent requests...\n")

    with ThreadPoolExecutor(
        max_workers=TOTAL_REQUESTS
    ) as executor:

        results = list(
            executor.map(
                decrease_stock,
                range(1, TOTAL_REQUESTS + 1),
            )
        )

    for result in results:
        print(
            f"Request {result['request']:02d} | "
            f"{result['replica']:7s} | "
            f"HTTP {result['status']}"
        )

    counts = Counter(
        result["status"] for result in results
    )

    primary_after = get_book(PRIMARY_URL)
    backup_after = get_book(BACKUP_URL)

    print("\n===== TEST RESULTS =====")

    print("Successful requests:", counts[200])
    print("Rejected requests:", counts[409])
    print("Primary stock:", primary_after["quantity"])
    print("Backup stock:", backup_after["quantity"])

    assert counts[200] == 4
    assert counts[409] == 6

    assert primary_after["quantity"] == 0
    assert backup_after["quantity"] == 0

    assert primary_after == backup_after

    print("Replica consistency: PASSED")
    print("Concurrent write test: PASSED")


if __name__ == "__main__":
    main()