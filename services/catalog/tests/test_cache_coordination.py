"""Test coordination of cache invalidation and Catalog writes."""

from unittest.mock import patch

import pytest

from app import create_app
from app.cache_client import CacheInvalidationError
from app.replication_client import ReplicationError


FRONTEND_URL = "http://frontend:5000"
PEER_URL = "http://catalog-2:5001"


@pytest.fixture
def app(tmp_path):

    application = create_app({
        "TESTING": True,
        "DATABASE_PATH": str(tmp_path / "catalog.db"),
        "REPLICA_ROLE": "primary",
        "PEER_URL": PEER_URL,
        "FRONTEND_URL": FRONTEND_URL,
        "SYNCHRONOUS_REPLICATION": True,
        "CACHE_INVALIDATION_ENABLED": True,
        "CACHE_TIMEOUT": 3,
        "REPLICATION_TIMEOUT": 3,
    })

    return application


@pytest.fixture
def client(app):
    return app.test_client()


def get_book(client, book_id=2):

    response = client.get(f"/info/{book_id}")

    assert response.status_code == 200

    return response.get_json()


def test_correct_operation_order(app, client):

    events = []

    old_price = get_book(client)["price"]
    new_price = old_price + 10

    repository = app.extensions[
        "catalog_repository"
    ]

    original_update = repository.update_price

    def invalidate(url, book_id, timeout):

        assert get_book(client)["price"] == old_price

        events.append("invalidate")

    def update(*args, **kwargs):

        events.append("write")

        return original_update(*args, **kwargs)

    def replicate(url, books, timeout):

        book = next(
            b for b in books if b["id"] == 2
        )

        assert book["price"] == new_price

        events.append("replicate")

    def release(url, book_id, timeout):

        assert get_book(client)["price"] == new_price

        events.append("release")

    with patch(
        "app.write_coordinator.invalidate_book",
        side_effect=invalidate,
    ), patch.object(
        repository,
        "update_price",
        side_effect=update,
    ), patch(
        "app.write_coordinator.send_snapshot",
        side_effect=replicate,
    ), patch(
        "app.write_coordinator.release_book",
        side_effect=release,
    ):

        response = client.put(
            "/update/price/2",
            json={"price": new_price},
        )

    assert response.status_code == 200

    assert events == [
        "invalidate",
        "write",
        "replicate",
        "release",
    ]


@pytest.mark.parametrize(
    "endpoint, data",
    [
        ("/update/price/2", {"price": 70}),
        ("/update/stock/increase/2", {"amount": 2}),
        ("/update/stock/decrease/2", {"amount": 1}),
    ],
)
def test_all_write_operations_invalidate(
    client, endpoint, data
):

    with patch(
        "app.write_coordinator.invalidate_book"
    ) as invalidate, patch(
        "app.write_coordinator.send_snapshot"
    ) as replicate, patch(
        "app.write_coordinator.release_book"
    ) as release:

        response = client.put(
            endpoint,
            json=data,
        )

    assert response.status_code == 200

    invalidate.assert_called_once_with(
        FRONTEND_URL, 2, 3
    )

    replicate.assert_called_once()

    release.assert_called_once_with(
        FRONTEND_URL, 2, 3
    )


def test_invalidation_failure_prevents_write(
    app, client
):

    before = get_book(client)

    with patch(
        "app.write_coordinator.invalidate_book",
        side_effect=CacheInvalidationError(
            "Frontend unavailable"
        ),
    ), patch(
        "app.write_coordinator.send_snapshot"
    ) as replicate, patch(
        "app.write_coordinator.release_book"
    ) as release:

        response = client.put(
            "/update/price/2",
            json={"price": 90},
        )

    assert response.status_code == 503

    assert response.get_json()["error"] == (
        "cache_invalidation_failed"
    )

    assert get_book(client) == before

    replicate.assert_not_called()
    release.assert_not_called()

    assert app.extensions[
        "replication_failed"
    ] is True


def test_replication_failure_keeps_cache_blocked(
    app, client
):

    with patch(
        "app.write_coordinator.invalidate_book"
    ), patch(
        "app.write_coordinator.send_snapshot",
        side_effect=ReplicationError(
            "Backup unavailable"
        ),
    ), patch(
        "app.write_coordinator.release_book"
    ) as release:

        response = client.put(
            "/update/price/2",
            json={"price": 90},
        )

    assert response.status_code == 503

    assert get_book(client)["price"] == 90

    release.assert_not_called()

    assert 2 in app.extensions[
        "pending_cache_entries"
    ]

    assert app.extensions[
        "replication_failed"
    ] is True


def test_release_failure_requires_recovery(
    app, client
):

    with patch(
        "app.write_coordinator.invalidate_book"
    ), patch(
        "app.write_coordinator.send_snapshot"
    ), patch(
        "app.write_coordinator.release_book",
        side_effect=CacheInvalidationError(
            "Release failed"
        ),
    ):

        response = client.put(
            "/update/price/2",
            json={"price": 90},
        )

    assert response.status_code == 503

    assert response.get_json()["error"] == (
        "cache_release_failed"
    )

    assert app.extensions[
        "replication_failed"
    ] is True

    assert 2 in app.extensions[
        "pending_cache_entries"
    ]


def test_rejected_write_releases_cache(
    app, client
):

    before = get_book(client)

    with patch(
        "app.write_coordinator.invalidate_book"
    ) as invalidate, patch(
        "app.write_coordinator.send_snapshot"
    ) as replicate, patch(
        "app.write_coordinator.release_book"
    ) as release:

        response = client.put(
            "/update/price/2",
            json={"price": -10},
        )

    assert response.status_code == 400

    assert get_book(client) == before

    invalidate.assert_called_once()

    replicate.assert_not_called()

    release.assert_called_once()

    assert not app.extensions[
        "pending_cache_entries"
    ]


def test_recovery_replicates_before_release(
    app, client
):

    events = []

    app.extensions["replication_failed"] = True

    app.extensions["pending_cache_entries"] = {2}

    def replicate(url, books, timeout):

        events.append("replicate")

        return {
            "status": "synchronized",
            "book_count": len(books),
        }

    def release(url, book_id, timeout):

        events.append("release")

    with patch(
        "app.replication.send_snapshot",
        side_effect=replicate,
    ), patch(
        "app.write_coordinator.release_book",
        side_effect=release,
    ):

        response = client.post("/internal/sync")

    assert response.status_code == 200

    assert events == [
        "replicate",
        "release",
    ]

    assert app.extensions[
        "replication_failed"
    ] is False

    assert not app.extensions[
        "pending_cache_entries"
    ]


def test_failed_recovery_does_not_release_cache(
    app, client
):

    app.extensions["replication_failed"] = True

    app.extensions["pending_cache_entries"] = {2}

    with patch(
        "app.replication.send_snapshot",
        side_effect=ReplicationError(
            "Backup unavailable"
        ),
    ), patch(
        "app.write_coordinator.release_book"
    ) as release:

        response = client.post("/internal/sync")

    assert response.status_code == 503

    release.assert_not_called()

    assert app.extensions[
        "replication_failed"
    ] is True

    assert 2 in app.extensions[
        "pending_cache_entries"
    ]


def test_recovery_release_failure(
    app, client
):

    app.extensions["replication_failed"] = True

    app.extensions["pending_cache_entries"] = {2}

    with patch(
        "app.replication.send_snapshot",
        return_value={
            "status": "synchronized",
            "book_count": 7,
        },
    ), patch(
        "app.write_coordinator.release_book",
        side_effect=CacheInvalidationError(
            "Release failed"
        ),
    ):

        response = client.post("/internal/sync")

    assert response.status_code == 503

    assert app.extensions[
        "replication_failed"
    ] is True

    assert 2 in app.extensions[
        "pending_cache_entries"
    ]


def test_cache_invalidation_can_be_disabled(
    app, client
):

    app.config["CACHE_INVALIDATION_ENABLED"] = False

    with patch(
        "app.write_coordinator.invalidate_book"
    ) as invalidate, patch(
        "app.write_coordinator.send_snapshot"
    ) as replicate, patch(
        "app.write_coordinator.release_book"
    ) as release:

        response = client.put(
            "/update/price/2",
            json={"price": 80},
        )

    assert response.status_code == 200

    invalidate.assert_not_called()
    release.assert_not_called()

    replicate.assert_called_once()


def test_backup_does_not_invalidate_cache(
    app, client
):

    app.config["REPLICA_ROLE"] = "backup"

    before = get_book(client)

    with patch(
        "app.routes.forward_write",
        return_value=(
            {"message": "Price updated"},
            200,
        ),
    ) as forward, patch(
        "app.write_coordinator.invalidate_book"
    ) as invalidate, patch(
        "app.write_coordinator.send_snapshot"
    ) as replicate, patch(
        "app.write_coordinator.release_book"
    ) as release:

        response = client.put(
            "/update/price/2",
            json={"price": 80},
        )

    assert response.status_code == 200

    forward.assert_called_once()

    invalidate.assert_not_called()
    replicate.assert_not_called()
    release.assert_not_called()

    assert get_book(client) == before


def test_pending_recovery_blocks_new_writes(
    app, client
):

    app.extensions["replication_failed"] = True

    before = get_book(client)

    with patch(
        "app.write_coordinator.invalidate_book"
    ) as invalidate, patch(
        "app.write_coordinator.send_snapshot"
    ) as replicate:

        response = client.put(
            "/update/price/2",
            json={"price": 90},
        )

    assert response.status_code == 503

    assert response.get_json()["error"] == (
        "replication_recovery_required"
    )

    invalidate.assert_not_called()
    replicate.assert_not_called()

    assert get_book(client) == before