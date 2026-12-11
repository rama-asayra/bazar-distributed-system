"""Tests for server-push cache invalidation."""

from unittest.mock import patch

import pytest

from app import create_app


BOOK = {
    "title": "RPCs for Noobs",
    "quantity": 3,
    "price": 50.0,
}

UPDATED_BOOK = {
    "title": "RPCs for Noobs",
    "quantity": 2,
    "price": 65.0,
}


@pytest.fixture
def app():
    return create_app({
        "TESTING": True,
        "CACHE_ENABLED": True,
    })


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def cache(app):
    return app.extensions["book_cache"]


def test_invalidation_removes_cached_book(client, cache):
    cache.put(2, BOOK)

    response = client.post(
        "/internal/cache/invalidate",
        json={"book_id": 2},
    )

    assert response.status_code == 200

    assert response.get_json() == {
        "status": "invalidated",
        "book_id": 2,
    }

    assert cache.get(2) is None
    assert cache.size() == 0


def test_invalidation_blocks_book(client, cache):
    client.post(
        "/internal/cache/invalidate",
        json={"book_id": 2},
    )

    assert cache.is_blocked(2) is True


def test_blocked_lookup_returns_503(client):
    client.post(
        "/internal/cache/invalidate",
        json={"book_id": 2},
    )

    with patch(
        "app.routes.catalog_client.get_book"
    ) as mock_get:

        response = client.get("/info/2")

        assert response.status_code == 503

        assert response.get_json()["error"] == (
            "book_update_in_progress"
        )

        mock_get.assert_not_called()


def test_blocked_book_cannot_be_cached(cache):
    cache.begin_update(2)

    result = cache.put(2, BOOK)

    assert result is False
    assert cache.get(2) is None


def test_release_unblocks_book(client, cache):
    cache.begin_update(2)

    response = client.post(
        "/internal/cache/release",
        json={"book_id": 2},
    )

    assert response.status_code == 200

    assert response.get_json() == {
        "status": "released",
        "book_id": 2,
    }

    assert cache.is_blocked(2) is False


def test_lookup_after_release_fetches_new_data(
    client, cache
):
    cache.put(2, BOOK)

    client.post(
        "/internal/cache/invalidate",
        json={"book_id": 2},
    )

    client.post(
        "/internal/cache/release",
        json={"book_id": 2},
    )

    with patch(
        "app.routes.catalog_client.get_book",
        return_value=UPDATED_BOOK,
    ) as mock_get:

        first = client.get("/info/2")
        second = client.get("/info/2")

        assert first.status_code == 200
        assert first.headers["X-Cache"] == "MISS"

        assert second.status_code == 200
        assert second.headers["X-Cache"] == "HIT"

        assert first.get_json() == UPDATED_BOOK
        assert second.get_json() == UPDATED_BOOK

        mock_get.assert_called_once_with(2)


def test_invalidation_does_not_affect_other_books(
    client, cache
):
    cache.put(2, BOOK)
    cache.put(3, {"title": "Another Book"})

    client.post(
        "/internal/cache/invalidate",
        json={"book_id": 2},
    )

    assert cache.get(2) is None

    assert cache.get(3) == {
        "title": "Another Book"
    }

    assert cache.is_blocked(3) is False


def test_invalidation_of_uncached_book(client, cache):
    response = client.post(
        "/internal/cache/invalidate",
        json={"book_id": 999},
    )

    assert response.status_code == 200
    assert cache.is_blocked(999) is True


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"book_id": "2"},
        {"book_id": -1},
        {"book_id": 0},
        {"book_id": True},
    ],
)
def test_invalid_book_id(client, payload):
    response = client.post(
        "/internal/cache/invalidate",
        json=payload,
    )

    assert response.status_code == 400


def test_invalid_release_request(client):
    response = client.post(
        "/internal/cache/release",
        json={},
    )

    assert response.status_code == 400


def test_stale_lookup_cannot_refill_cache(cache):
    blocked, book, version = cache.begin_lookup(2)

    assert blocked is False
    assert book is None

    cache.begin_update(2)
    cache.end_update(2)

    accepted = cache.finish_lookup(
        2,
        BOOK,
        version,
    )

    assert accepted is False
    assert cache.get(2) is None


def test_invalidation_during_backend_lookup(
    client, cache
):
    def backend_lookup(item_id):
        cache.begin_update(item_id)
        cache.end_update(item_id)

        return BOOK

    with patch(
        "app.routes.catalog_client.get_book",
        side_effect=backend_lookup,
    ):
        response = client.get("/info/2")

        assert response.status_code == 503
        assert cache.get(2) is None


def test_blocked_lookup_with_cache_disabled(
    app, client, cache
):
    app.config["CACHE_ENABLED"] = False

    cache.begin_update(2)

    with patch(
        "app.routes.catalog_client.get_book"
    ) as mock_get:

        response = client.get("/info/2")

        assert response.status_code == 503

        mock_get.assert_not_called()