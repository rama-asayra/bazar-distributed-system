"""Tests for Catalog replica snapshot synchronization."""

import pytest

from app import create_app


@pytest.fixture
def primary_app(tmp_path):
    app = create_app({
        "TESTING": True,
        "DATABASE_PATH": str(tmp_path / "primary.db"),
        "REPLICA_ROLE": "primary",
    })

    return app


@pytest.fixture
def backup_app(tmp_path):
    app = create_app({
        "TESTING": True,
        "DATABASE_PATH": str(tmp_path / "backup.db"),
        "REPLICA_ROLE": "backup",
    })

    return app


def test_primary_exports_snapshot(primary_app):
    client = primary_app.test_client()

    response = client.get("/internal/snapshot")

    assert response.status_code == 200

    books = response.get_json()["books"]

    assert len(books) == 7
    assert [book["id"] for book in books] == list(range(1, 8))


def test_backup_cannot_export_snapshot(backup_app):
    client = backup_app.test_client()

    response = client.get("/internal/snapshot")

    assert response.status_code == 403
    assert response.get_json()["error"] == "not_primary"


def test_primary_cannot_import_snapshot(primary_app):
    client = primary_app.test_client()

    response = client.post(
        "/internal/snapshot",
        json={"books": []},
    )

    assert response.status_code == 403
    assert response.get_json()["error"] == "not_backup"


def test_backup_applies_primary_snapshot(
    primary_app,
    backup_app,
):
    primary_repository = primary_app.extensions[
        "catalog_repository"
    ]

    primary_repository.decrease_stock(2, 2)
    primary_repository.update_price(2, 65.0)

    primary_client = primary_app.test_client()
    backup_client = backup_app.test_client()

    snapshot = primary_client.get(
        "/internal/snapshot"
    ).get_json()

    response = backup_client.post(
        "/internal/snapshot",
        json=snapshot,
    )

    assert response.status_code == 200
    assert response.get_json()["book_count"] == 7

    backup_repository = backup_app.extensions[
        "catalog_repository"
    ]

    assert (
        primary_repository.get_all_books()
        == backup_repository.get_all_books()
    )


def test_invalid_snapshot_is_rejected(backup_app):
    client = backup_app.test_client()

    response = client.post(
        "/internal/snapshot",
        json={"books": "invalid"},
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "invalid_snapshot"


def test_failed_snapshot_preserves_existing_data(backup_app):
    repository = backup_app.extensions[
        "catalog_repository"
    ]

    original_books = repository.get_all_books()

    invalid_books = [
        original_books[0],
        {
            "id": 99,
            "title": "Invalid Book",
            "topic": "test",
            "quantity": -10,
            "price": 50.0,
        },
    ]

    client = backup_app.test_client()

    response = client.post(
        "/internal/snapshot",
        json={"books": invalid_books},
    )

    assert response.status_code == 400

    assert repository.get_all_books() == original_books


def test_repeated_snapshot_is_safe(
    primary_app,
    backup_app,
):
    primary_client = primary_app.test_client()
    backup_client = backup_app.test_client()

    snapshot = primary_client.get(
        "/internal/snapshot"
    ).get_json()

    for _ in range(2):
        response = backup_client.post(
            "/internal/snapshot",
            json=snapshot,
        )

        assert response.status_code == 200

    repository = backup_app.extensions[
        "catalog_repository"
    ]

    assert len(repository.get_all_books()) == 7
    assert repository.get_all_books() == snapshot["books"]