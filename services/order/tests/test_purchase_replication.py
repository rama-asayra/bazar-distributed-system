from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import pytest

from app import create_app
from app import config, repository
from app import purchase_coordinator as coordinator

from app.replication_client import ReplicationError


PEER_URL = "http://order-2:5002"

BOOK = {
    "title": "RPCs for Noobs",
    "quantity": 10,
    "price": 50.0,
}


@pytest.fixture
def app(monkeypatch, tmp_path):

    monkeypatch.setattr(
        repository,
        "DB_PATH",
        str(tmp_path / "orders.db"),
    )

    monkeypatch.setattr(
        config,
        "REPLICA_ROLE",
        "primary",
    )

    monkeypatch.setattr(
        config,
        "SYNCHRONOUS_REPLICATION",
        True,
    )

    monkeypatch.setattr(
        config,
        "PEER_URL",
        PEER_URL,
    )

    monkeypatch.setattr(
        config,
        "REPLICATION_TIMEOUT",
        3,
    )

    monkeypatch.setattr(
        coordinator,
        "replication_failed",
        False,
    )

    application = create_app()
    application.config["TESTING"] = True

    return application


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def catalog_mock():

    with patch(
        "app.routes.catalog.get_item",
        return_value=BOOK.copy(),
    ) as get_item, patch(
        "app.routes.catalog.decrement_stock"
    ) as decrement:

        yield get_item, decrement


def test_successful_purchase_replicates_order(
    client, catalog_mock
):

    with patch(
        "app.routes.send_snapshot"
    ) as send:

        response = client.post("/purchase/2")

    assert response.status_code == 201

    send.assert_called_once_with(
        PEER_URL,
        repository.get_orders_snapshot(),
        3,
    )

    assert len(repository.get_all_orders()) == 1


def test_snapshot_contains_new_order(
    client, catalog_mock
):

    with patch(
        "app.routes.send_snapshot"
    ) as send:

        response = client.post("/purchase/2")

    assert response.status_code == 201

    snapshot = send.call_args.args[1]

    assert len(snapshot) == 1
    assert snapshot[0]["item_id"] == 2
    assert snapshot[0]["title"] == BOOK["title"]


def test_replication_occurs_after_local_insert(
    client, catalog_mock
):

    def verify_snapshot(url, orders, timeout):

        assert len(repository.get_all_orders()) == 1
        assert len(orders) == 1

    with patch(
        "app.routes.send_snapshot",
        side_effect=verify_snapshot,
    ):

        response = client.post("/purchase/2")

    assert response.status_code == 201


def test_out_of_stock_does_not_replicate(
    client, catalog_mock
):

    get_item, decrement = catalog_mock

    get_item.return_value = {
        **BOOK,
        "quantity": 0,
    }

    with patch(
        "app.routes.send_snapshot"
    ) as send:

        response = client.post("/purchase/2")

    assert response.status_code == 409

    send.assert_not_called()
    decrement.assert_not_called()

    assert repository.get_all_orders() == []


def test_replication_failure_returns_503(
    client, catalog_mock
):

    with patch(
        "app.routes.send_snapshot",
        side_effect=ReplicationError(
            "Backup unavailable"
        ),
    ):

        response = client.post("/purchase/2")

    assert response.status_code == 503

    assert (
        response.get_json()["error"]
        == "replication_failed"
    )

    assert coordinator.replication_failed is True

    # Local order remains recorded.
    assert len(repository.get_all_orders()) == 1


def test_failure_blocks_further_purchases(
    client, catalog_mock
):

    coordinator.replication_failed = True

    get_item, decrement = catalog_mock

    with patch(
        "app.routes.send_snapshot"
    ) as send:

        response = client.post("/purchase/2")

    assert response.status_code == 503

    assert (
        response.get_json()["error"]
        == "recovery_required"
    )

    get_item.assert_not_called()
    decrement.assert_not_called()
    send.assert_not_called()

    assert repository.get_all_orders() == []


def test_successful_sync_clears_failure(
    client, catalog_mock
):

    coordinator.replication_failed = True

    with patch(
        "app.replication.send_snapshot",
        return_value={
            "status": "synchronized",
            "order_count": 0,
        },
    ):

        response = client.post("/internal/sync")

    assert response.status_code == 200

    assert coordinator.replication_failed is False


def test_failed_sync_keeps_purchases_blocked(
    client, catalog_mock
):

    coordinator.replication_failed = True

    with patch(
        "app.replication.send_snapshot",
        side_effect=ReplicationError(
            "Backup unavailable"
        ),
    ):

        response = client.post("/internal/sync")

    assert response.status_code == 503

    assert coordinator.replication_failed is True

    response = client.post("/purchase/2")

    assert response.status_code == 503

    assert (
        response.get_json()["error"]
        == "recovery_required"
    )


def test_purchase_resumes_after_recovery(
    client, catalog_mock
):

    coordinator.replication_failed = True

    with patch(
        "app.replication.send_snapshot",
        return_value={
            "status": "synchronized",
            "order_count": 0,
        },
    ):

        recovery = client.post("/internal/sync")

    assert recovery.status_code == 200

    with patch(
        "app.routes.send_snapshot"
    ) as send:

        response = client.post("/purchase/2")

    assert response.status_code == 201

    send.assert_called_once()


def test_disabled_replication(
    client, catalog_mock, monkeypatch
):

    monkeypatch.setattr(
        config,
        "SYNCHRONOUS_REPLICATION",
        False,
    )

    with patch(
        "app.routes.send_snapshot"
    ) as send:

        response = client.post("/purchase/2")

    assert response.status_code == 201

    send.assert_not_called()

    assert len(repository.get_all_orders()) == 1


def test_concurrent_purchases_replicate_in_order(
    app, catalog_mock
):

    snapshot_sizes = []

    def record_snapshot(url, orders, timeout):

        snapshot_sizes.append(len(orders))

    def buy(_):

        with app.test_client() as client:

            response = client.post("/purchase/2")

            return response.status_code

    with patch(
        "app.routes.send_snapshot",
        side_effect=record_snapshot,
    ):

        with ThreadPoolExecutor(
            max_workers=10
        ) as executor:

            results = list(
                executor.map(buy, range(10))
            )

    assert results == [201] * 10

    assert snapshot_sizes == list(
        range(1, 11)
    )

    assert len(repository.get_all_orders()) == 10


def test_backup_does_not_replicate_forwarded_purchase(
    client, monkeypatch
):

    monkeypatch.setattr(
        config,
        "REPLICA_ROLE",
        "backup",
    )

    result = {
        "message": "bought book RPCs for Noobs",
        "order": {
            "id": 1,
            "item_id": 2,
            "title": BOOK["title"],
        },
    }

    with patch(
        "app.routes.forward_purchase",
        return_value=(result, 201),
    ) as forward, patch(
        "app.routes.send_snapshot"
    ) as send:

        response = client.post("/purchase/2")

    assert response.status_code == 201

    forward.assert_called_once()
    send.assert_not_called()

    assert repository.get_all_orders() == []