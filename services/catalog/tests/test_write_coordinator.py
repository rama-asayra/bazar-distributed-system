"""Tests for synchronous Catalog write replication."""

from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from unittest.mock import patch

import pytest

from app import create_app
from app.replication_client import ReplicationError


PEER_URL = "http://catalog-2:5001"


@pytest.fixture
def app(tmp_path):
    return create_app({
        "TESTING": True,
        "DATABASE_PATH": str(tmp_path / "primary.db"),
        "REPLICA_ROLE": "primary",
        "PEER_URL": PEER_URL,
        "REPLICATION_TIMEOUT": 3,
        "SYNCHRONOUS_REPLICATION": True,
    })


@pytest.fixture
def client(app):
    return app.test_client()


def get_repository(app):
    return app.extensions["catalog_repository"]


def acknowledge(peer_url, books, timeout):
    return {
        "status": "synchronized",
        "book_count": len(books),
    }


@pytest.mark.parametrize(
    "endpoint, data",
    [
        ("/update/price/2", {"price": 65}),
        ("/update/stock/increase/2", {"amount": 2}),
        ("/update/stock/decrease/2", {"amount": 1}),
    ],
)
def test_successful_write_is_replicated(
    app, client, endpoint, data
):
    with patch(
        "app.write_coordinator.send_snapshot",
        side_effect=acknowledge,
    ) as mock_send:

        response = client.put(endpoint, json=data)

        assert response.status_code == 200

        books = get_repository(app).get_all_books()

        mock_send.assert_called_once_with(
            PEER_URL,
            books,
            3,
        )


def test_snapshot_contains_updated_price(app, client):
    with patch(
        "app.write_coordinator.send_snapshot",
        side_effect=acknowledge,
    ) as mock_send:

        response = client.put(
            "/update/price/2",
            json={"price": 65},
        )

        assert response.status_code == 200

        books = mock_send.call_args.args[1]

        book = next(
            book for book in books
            if book["id"] == 2
        )

        assert book["price"] == 65


def test_rejected_write_is_not_replicated(client):
    with patch(
        "app.write_coordinator.send_snapshot"
    ) as mock_send:

        response = client.put(
            "/update/stock/decrease/2",
            json={"amount": 100},
        )

        assert response.status_code == 409

        mock_send.assert_not_called()


def test_invalid_write_is_not_replicated(client):
    with patch(
        "app.write_coordinator.send_snapshot"
    ) as mock_send:

        response = client.put(
            "/update/price/2",
            json={"price": -10},
        )

        assert response.status_code == 400

        mock_send.assert_not_called()


def test_replication_failure_returns_503(app, client):
    with patch(
        "app.write_coordinator.send_snapshot",
        side_effect=ReplicationError(
            "Backup unavailable"
        ),
    ):

        response = client.put(
            "/update/price/2",
            json={"price": 65},
        )

        assert response.status_code == 503

        assert response.get_json()["error"] == (
            "replication_failed"
        )

        assert app.extensions["replication_failed"] is True

        book = get_repository(app).get_book_by_id(2)

        assert book.price == 65


def test_failure_blocks_subsequent_writes(app, client):
    app.extensions["replication_failed"] = True

    before = get_repository(app).get_all_books()

    with patch(
        "app.write_coordinator.send_snapshot"
    ) as mock_send:

        response = client.put(
            "/update/stock/increase/2",
            json={"amount": 2},
        )

        assert response.status_code == 503

        assert response.get_json()["error"] == (
            "replication_recovery_required"
        )

        mock_send.assert_not_called()

    assert get_repository(app).get_all_books() == before


def test_successful_recovery_allows_writes(app, client):
    app.extensions["replication_failed"] = True

    with patch(
        "app.replication.send_snapshot",
        side_effect=acknowledge,
    ):

        response = client.post("/internal/sync")

        assert response.status_code == 200

    assert app.extensions["replication_failed"] is False

    with patch(
        "app.write_coordinator.send_snapshot",
        side_effect=acknowledge,
    ):

        response = client.put(
            "/update/price/2",
            json={"price": 70},
        )

        assert response.status_code == 200


def test_failed_recovery_keeps_writes_blocked(app, client):
    app.extensions["replication_failed"] = True

    with patch(
        "app.replication.send_snapshot",
        side_effect=ReplicationError(
            "Backup unavailable"
        ),
    ):

        response = client.post("/internal/sync")

        assert response.status_code == 503

    assert app.extensions["replication_failed"] is True


def test_replication_can_be_disabled(app, client):
    app.config["SYNCHRONOUS_REPLICATION"] = False

    with patch(
        "app.write_coordinator.send_snapshot"
    ) as mock_send:

        response = client.put(
            "/update/price/2",
            json={"price": 65},
        )

        assert response.status_code == 200

        mock_send.assert_not_called()


def test_concurrent_writes_are_serialized(app):
    repository = get_repository(app)

    initial_stock = repository.get_book_by_id(2).quantity

    replicated_quantities = []
    result_lock = Lock()

    def record_snapshot(peer_url, books, timeout):
        book = next(
            book for book in books
            if book["id"] == 2
        )

        with result_lock:
            replicated_quantities.append(
                book["quantity"]
            )

        return acknowledge(
            peer_url,
            books,
            timeout,
        )

    def decrease_stock(_):
        with app.test_client() as client:
            response = client.put(
                "/update/stock/decrease/2",
                json={"amount": 1},
            )

            return response.status_code

    with patch(
        "app.write_coordinator.send_snapshot",
        side_effect=record_snapshot,
    ):

        with ThreadPoolExecutor(max_workers=10) as executor:
            results = list(
                executor.map(
                    decrease_stock,
                    range(10),
                )
            )

    assert results.count(200) == initial_stock

    assert results.count(409) == 10 - initial_stock

    assert repository.get_book_by_id(2).quantity == 0

    assert replicated_quantities == list(
        range(initial_stock - 1, -1, -1)
    )