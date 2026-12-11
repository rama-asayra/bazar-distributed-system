"""Tests for primary-backup purchase forwarding."""

from unittest.mock import patch

import pytest

from app import create_app, config, repository
from app.purchase_client import PurchaseForwardingError


PRIMARY_URL = "http://order-1:5002"

PURCHASE_RESULT = {
    "message": "bought book RPCs for Noobs",
    "order": {
        "id": 1,
        "item_id": 2,
        "title": "RPCs for Noobs",
    },
}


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

    monkeypatch.setattr(
        config,
        "PEER_URL",
        PRIMARY_URL,
    )

    monkeypatch.setattr(
        config,
        "PURCHASE_FORWARD_TIMEOUT",
        15,
    )

    app = create_app()
    app.config["TESTING"] = True

    return app.test_client()


def test_backup_forwards_purchase(backup_client):

    with patch(
        "app.routes.forward_purchase",
        return_value=(PURCHASE_RESULT, 201),
    ) as mock_forward:

        response = backup_client.post(
            "/purchase/2"
        )

        assert response.status_code == 201
        assert response.get_json() == PURCHASE_RESULT

        mock_forward.assert_called_once_with(
            PRIMARY_URL, 2, 15
        )


def test_backup_does_not_contact_catalog(backup_client):

    with (
        patch(
            "app.routes.forward_purchase",
            return_value=(PURCHASE_RESULT, 201),
        ),
        patch("app.routes.catalog.get_item") as mock_get,
        patch(
            "app.routes.catalog.decrement_stock"
        ) as mock_decrement,
    ):

        response = backup_client.post(
            "/purchase/2"
        )

        assert response.status_code == 201

        mock_get.assert_not_called()
        mock_decrement.assert_not_called()


def test_backup_does_not_create_local_order(backup_client):

    with (
        patch(
            "app.routes.forward_purchase",
            return_value=(PURCHASE_RESULT, 201),
        ),
        patch(
            "app.routes.repository.add_order"
        ) as mock_add,
    ):

        response = backup_client.post(
            "/purchase/2"
        )

        assert response.status_code == 201
        mock_add.assert_not_called()

    assert repository.get_orders_snapshot() == []


@pytest.mark.parametrize(
    "status_code",
    [404, 409, 500, 503],
)
def test_backup_preserves_primary_errors(
    backup_client, status_code
):

    error = {"error": "Purchase failed"}

    with patch(
        "app.routes.forward_purchase",
        return_value=(error, status_code),
    ):

        response = backup_client.post(
            "/purchase/2"
        )

        assert response.status_code == status_code
        assert response.get_json() == error

    assert repository.get_orders_snapshot() == []


def test_backup_returns_503_when_primary_unavailable(
    backup_client,
):

    with (
        patch(
            "app.routes.forward_purchase",
            side_effect=PurchaseForwardingError(
                "Order primary is unavailable."
            ),
        ),
        patch(
            "app.routes.catalog.decrement_stock"
        ) as mock_decrement,
    ):

        response = backup_client.post(
            "/purchase/2"
        )

        assert response.status_code == 503

        assert response.get_json() == {
            "error": "purchase_forwarding_failed",
            "message": "Order primary is unavailable.",
        }

        mock_decrement.assert_not_called()

    assert repository.get_orders_snapshot() == []


def test_backup_reads_orders_locally(backup_client):

    orders = [
        {
            "id": 1,
            "item_id": 2,
            "title": "RPCs for Noobs",
            "created_at": "2026-12-11T10:00:00+00:00",
        }
    ]

    repository.replace_all_orders(orders)

    with patch(
        "app.routes.forward_purchase"
    ) as mock_forward:

        response = backup_client.get("/orders")

        assert response.status_code == 200
        assert response.get_json() == orders

        mock_forward.assert_not_called()


def test_primary_does_not_forward_purchase(
    backup_client, monkeypatch
):

    monkeypatch.setattr(
        config,
        "REPLICA_ROLE",
        "primary",
    )

    with (
        patch(
            "app.routes.forward_purchase"
        ) as mock_forward,
        patch(
            "app.routes.catalog.get_item",
            return_value={
                "title": "RPCs for Noobs",
                "quantity": 3,
                "price": 50.0,
            },
        ),
        patch(
            "app.routes.catalog.decrement_stock"
        ) as mock_decrement,
    ):

        response = backup_client.post(
            "/purchase/2"
        )

        assert response.status_code == 201

        mock_forward.assert_not_called()
        mock_decrement.assert_called_once_with(2)

    assert len(repository.get_orders_snapshot()) == 1