"""Tests for initial Order replica synchronization."""

import pytest

from app import create_app, config, repository
from app.models import Order
from unittest.mock import patch

from app.replication_client import ReplicationError

@pytest.fixture
def primary_client(tmp_path, monkeypatch):
    monkeypatch.setattr(
        repository,
        "DB_PATH",
        str(tmp_path / "primary.db"),
    )

    monkeypatch.setattr(
        config,
        "REPLICA_ROLE",
        "primary",
    )

    app = create_app()
    app.config["TESTING"] = True

    return app.test_client()


@pytest.fixture
def backup_client(tmp_path, monkeypatch):
    monkeypatch.setattr(
        repository,
        "DB_PATH",
        str(tmp_path / "backup.db"),
    )

    monkeypatch.setattr(
        config,
        "REPLICA_ROLE",
        "backup",
    )

    app = create_app()
    app.config["TESTING"] = True

    return app.test_client()


ORDERS = [
    {
        "id": 1,
        "item_id": 2,
        "title": "RPCs for Noobs",
        "created_at": "2026-12-11T10:00:00+00:00",
    },
    {
        "id": 2,
        "item_id": 5,
        "title": "How to finish Project 3 on time",
        "created_at": "2026-12-11T11:00:00+00:00",
    },
]


def test_primary_exports_snapshot(primary_client):
    repository.add_order(
        Order(
            item_id=2,
            title="RPCs for Noobs",
        )
    )

    response = primary_client.get(
        "/internal/snapshot"
    )

    assert response.status_code == 200

    orders = response.get_json()["orders"]

    assert len(orders) == 1
    assert orders[0]["item_id"] == 2
    assert orders[0]["title"] == "RPCs for Noobs"
    assert orders[0]["id"] == 1
    assert orders[0]["created_at"]


def test_backup_cannot_export_snapshot(backup_client):
    response = backup_client.get(
        "/internal/snapshot"
    )

    assert response.status_code == 403
    assert response.get_json()["error"] == "not_primary"


def test_primary_cannot_import_snapshot(primary_client):
    response = primary_client.post(
        "/internal/snapshot",
        json={"orders": ORDERS},
    )

    assert response.status_code == 403
    assert response.get_json()["error"] == "not_backup"


def test_backup_applies_snapshot(backup_client):
    response = backup_client.post(
        "/internal/snapshot",
        json={"orders": ORDERS},
    )

    assert response.status_code == 200

    assert response.get_json() == {
        "status": "synchronized",
        "order_count": 2,
    }

    assert repository.get_orders_snapshot() == ORDERS


def test_snapshot_replaces_existing_orders(backup_client):
    repository.add_order(
        Order(
            item_id=3,
            title="Old Order",
        )
    )

    response = backup_client.post(
        "/internal/snapshot",
        json={"orders": ORDERS},
    )

    assert response.status_code == 200
    assert repository.get_orders_snapshot() == ORDERS


def test_repeated_snapshot_does_not_duplicate_orders(
    backup_client,
):
    for _ in range(3):
        response = backup_client.post(
            "/internal/snapshot",
            json={"orders": ORDERS},
        )

        assert response.status_code == 200

    stored = repository.get_orders_snapshot()

    assert len(stored) == 2
    assert stored == ORDERS


def test_empty_snapshot_clears_backup(backup_client):
    repository.replace_all_orders(ORDERS)

    response = backup_client.post(
        "/internal/snapshot",
        json={"orders": []},
    )

    assert response.status_code == 200
    assert response.get_json()["order_count"] == 0
    assert repository.get_orders_snapshot() == []


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"orders": "invalid"},
        {"orders": None},
        {"orders": [{"id": 1}]},
    ],
)
def test_invalid_snapshot_is_rejected(
    backup_client, payload
):
    response = backup_client.post(
        "/internal/snapshot",
        json=payload,
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == (
        "invalid_snapshot"
    )


def test_failed_snapshot_preserves_existing_orders(
    backup_client,
):
    repository.replace_all_orders(ORDERS)

    invalid_orders = [
        ORDERS[0].copy(),
        ORDERS[1].copy(),
    ]

    invalid_orders[1]["id"] = invalid_orders[0]["id"]

    response = backup_client.post(
        "/internal/snapshot",
        json={"orders": invalid_orders},
    )

    assert response.status_code == 400
    assert repository.get_orders_snapshot() == ORDERS


def test_snapshot_preserves_original_order_ids(
    backup_client,
):
    orders = [
        {
            "id": 10,
            "item_id": 2,
            "title": "RPCs for Noobs",
            "created_at": "2026-12-11T10:00:00+00:00",
        }
    ]

    response = backup_client.post(
        "/internal/snapshot",
        json={"orders": orders},
    )

    assert response.status_code == 200

    stored = repository.get_orders_snapshot()

    assert stored[0]["id"] == 10
    assert stored[0]["created_at"] == orders[0]["created_at"]

def test_primary_synchronizes_backup(
    primary_client, monkeypatch
):
    monkeypatch.setattr(
        config,
        "PEER_URL",
        "http://order-2:5002",
    )

    monkeypatch.setattr(
        config,
        "REPLICATION_TIMEOUT",
        3,
    )

    repository.replace_all_orders(ORDERS)

    acknowledgment = {
        "status": "synchronized",
        "order_count": len(ORDERS),
    }

    with patch(
        "app.replication.send_snapshot",
        return_value=acknowledgment,
    ) as mock_send:

        response = primary_client.post(
            "/internal/sync"
        )

        assert response.status_code == 200

        assert response.get_json() == {
            "status": "synchronized",
            "order_count": len(ORDERS),
            "peer": "http://order-2:5002",
        }

        mock_send.assert_called_once_with(
            "http://order-2:5002",
            ORDERS,
            3,
        )


def test_backup_cannot_initiate_sync(
    backup_client,
):
    with patch(
        "app.replication.send_snapshot"
    ) as mock_send:

        response = backup_client.post(
            "/internal/sync"
        )

        assert response.status_code == 403

        assert response.get_json() == {
            "error": "not_primary"
        }

        mock_send.assert_not_called()


def test_sync_failure_returns_503(
    primary_client, monkeypatch
):
    monkeypatch.setattr(
        config,
        "PEER_URL",
        "http://order-2:5002",
    )

    repository.replace_all_orders(ORDERS)

    with patch(
        "app.replication.send_snapshot",
        side_effect=ReplicationError(
            "Order backup is unavailable."
        ),
    ):

        response = primary_client.post(
            "/internal/sync"
        )

        assert response.status_code == 503

        assert response.get_json() == {
            "error": "replication_failed",
            "message": "Order backup is unavailable.",
        }

        assert repository.get_orders_snapshot() == ORDERS