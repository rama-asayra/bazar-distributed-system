"""Test concurrent purchases across Order replicas."""

from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from threading import Barrier

import requests


BOOK_ID = 7
TOTAL_REQUESTS = 10

CATALOG_PRIMARY = "http://localhost:5001"
CATALOG_BACKUP = "http://localhost:5003"

ORDER_PRIMARY = "http://localhost:5002"
ORDER_BACKUP = "http://localhost:5004"

barrier = Barrier(TOTAL_REQUESTS)


def get_json(url):
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    return response.json()


def purchase(request_id):

    replica = (
        ORDER_PRIMARY
        if request_id % 2 == 0
        else ORDER_BACKUP
    )

    barrier.wait(timeout=15)

    response = requests.post(
        f"{replica}/purchase/{BOOK_ID}",
        timeout=60,
    )

    print(
        f"Request {request_id + 1}: "
        f"{replica} -> {response.status_code}"
    )

    return response.status_code


def main():

    primary_stock = get_json(
        f"{CATALOG_PRIMARY}/info/{BOOK_ID}"
    )["quantity"]

    backup_stock = get_json(
        f"{CATALOG_BACKUP}/info/{BOOK_ID}"
    )["quantity"]

    before_primary = get_json(
        f"{ORDER_PRIMARY}/orders"
    )

    before_backup = get_json(
        f"{ORDER_BACKUP}/orders"
    )

    assert primary_stock == backup_stock == 4
    assert before_primary == before_backup

    initial_orders = len(before_primary)

    print("Initial stock:", primary_stock)
    print("Initial orders:", initial_orders)
    print("=" * 50)

    with ThreadPoolExecutor(
        max_workers=TOTAL_REQUESTS
    ) as executor:

        results = list(
            executor.map(
                purchase,
                range(TOTAL_REQUESTS),
            )
        )

    counts = Counter(results)

    final_primary_stock = get_json(
        f"{CATALOG_PRIMARY}/info/{BOOK_ID}"
    )["quantity"]

    final_backup_stock = get_json(
        f"{CATALOG_BACKUP}/info/{BOOK_ID}"
    )["quantity"]

    primary_orders = get_json(
        f"{ORDER_PRIMARY}/orders"
    )

    backup_orders = get_json(
        f"{ORDER_BACKUP}/orders"
    )

    print("=" * 50)
    print("Successful purchases:", counts[201])
    print("Rejected purchases:", counts[409])
    print("Primary stock:", final_primary_stock)
    print("Backup stock:", final_backup_stock)
    print("Primary orders:", len(primary_orders))
    print("Backup orders:", len(backup_orders))
    print(
        "Orders consistent:",
        primary_orders == backup_orders,
    )

    assert counts[201] == 4
    assert counts[409] == 6

    assert final_primary_stock == 0
    assert final_backup_stock == 0

    assert len(primary_orders) == initial_orders + 4
    assert primary_orders == backup_orders

    print("=" * 50)
    print("ALL CONCURRENT PURCHASE TESTS PASSED")


if __name__ == "__main__":
    main()