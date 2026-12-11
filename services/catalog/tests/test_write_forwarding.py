"""Tests for primary-backup write forwarding."""

from unittest.mock import patch

import pytest

from app import create_app
from app.write_client import WriteForwardingError


@pytest.fixture
def primary_app(tmp_path):
    return create_app({
        "TESTING": True,
        "DATABASE_PATH": str(
            tmp_path / "primary.db"
        ),
        "REPLICA_ROLE": "primary",
        "PEER_URL": "http://catalog-2:5001",
        "REPLICATION_TIMEOUT": 3,
        "WRITE_FORWARD_TIMEOUT": 3,
    })


@pytest.fixture
def backup_app(tmp_path):
    return create_app({
        "TESTING": True,
        "DATABASE_PATH": str(
            tmp_path / "backup.db"
        ),
        "REPLICA_ROLE": "backup",
        "PEER_URL": "http://catalog-1:5001",
        "REPLICATION_TIMEOUT": 3,
        "WRITE_FORWARD_TIMEOUT": 3,
    })


@pytest.mark.parametrize(
    "endpoint, data",
    [
        (
            "/update/price/2",
            {"price": 65},
        ),
        (
            "/update/stock/increase/2",
            {"amount": 2},
        ),
        (
            "/update/stock/decrease/2",
            {"amount": 1},
        ),
    ],
)
def test_backup_forwards_write(
    backup_app, endpoint, data
):
    repository = backup_app.extensions[
        "catalog_repository"
    ]

    original_books = repository.get_all_books()

    result = {"message": "Update successful"}

    with patch(
        "app.routes.forward_write",
        return_value=(result, 200),
    ) as mock_forward:

        client = backup_app.test_client()

        response = client.put(
            endpoint,
            json=data,
        )

        assert response.status_code == 200
        assert response.get_json() == result

        mock_forward.assert_called_once_with(
            "http://catalog-1:5001",
            endpoint,
            data,
            3,
        )

    assert (
        repository.get_all_books()
        == original_books
    )


def test_primary_executes_write_locally(
    primary_app
):
    client = primary_app.test_client()

    with patch(
        "app.routes.forward_write"
    ) as mock_forward:

        response = client.put(
            "/update/price/2",
            json={"price": 65},
        )

        assert response.status_code == 200

        mock_forward.assert_not_called()

    response = client.get("/info/2")

    assert response.get_json()["price"] == 65


@pytest.mark.parametrize(
    "status_code", [400, 404, 409, 503]
)
def test_backup_preserves_primary_error(
    backup_app, status_code
):
    repository = backup_app.extensions[
        "catalog_repository"
    ]

    original_books = repository.get_all_books()

    result = {"error": "primary_error"}

    with patch(
        "app.routes.forward_write",
        return_value=(result, status_code),
    ):
        client = backup_app.test_client()

        response = client.put(
            "/update/stock/decrease/2",
            json={"amount": 100},
        )

        assert response.status_code == status_code
        assert response.get_json() == result

    assert (
        repository.get_all_books()
        == original_books
    )


def test_primary_failure_preserves_backup(
    backup_app
):
    repository = backup_app.extensions[
        "catalog_repository"
    ]

    original_books = repository.get_all_books()

    with patch(
        "app.routes.forward_write",
        side_effect=WriteForwardingError(
            "Primary replica is unavailable"
        ),
    ):
        client = backup_app.test_client()

        response = client.put(
            "/update/price/2",
            json={"price": 80},
        )

        assert response.status_code == 503

        assert response.get_json()["error"] == (
            "write_forwarding_failed"
        )

    assert (
        repository.get_all_books()
        == original_books
    )


def test_backup_reads_locally(backup_app):
    client = backup_app.test_client()

    with patch(
        "app.routes.forward_write"
    ) as mock_forward:

        response = client.get("/info/2")

        assert response.status_code == 200

        mock_forward.assert_not_called()


def test_backup_searches_locally(backup_app):
    client = backup_app.test_client()

    with patch(
        "app.routes.forward_write"
    ) as mock_forward:

        response = client.get(
            "/search/distributed%20systems"
        )

        assert response.status_code == 200

        mock_forward.assert_not_called()