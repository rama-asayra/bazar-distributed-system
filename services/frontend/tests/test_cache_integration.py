"""Tests for Frontend cache integration."""

from unittest.mock import patch

import pytest

from app import create_app
from app.clients import catalog_client


BOOK = {
    "title": "RPCs for Noobs",
    "quantity": 3,
    "price": 50.0,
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


def test_first_lookup_is_cache_miss(client):
    with patch(
        "app.routes.catalog_client.get_book",
        return_value=BOOK,
    ) as mock_get:

        response = client.get("/info/2")

        assert response.status_code == 200
        assert response.get_json() == BOOK
        assert response.headers["X-Cache"] == "MISS"

        mock_get.assert_called_once_with(2)


def test_repeated_lookup_is_cache_hit(client):
    with patch(
        "app.routes.catalog_client.get_book",
        return_value=BOOK,
    ) as mock_get:

        first = client.get("/info/2")
        second = client.get("/info/2")

        assert first.status_code == 200
        assert second.status_code == 200

        assert first.headers["X-Cache"] == "MISS"
        assert second.headers["X-Cache"] == "HIT"

        assert second.get_json() == BOOK

        mock_get.assert_called_once_with(2)


def test_different_books_have_separate_entries(client):
    another_book = {
        "title": "Another Book",
        "quantity": 8,
        "price": 40.0,
    }

    with patch(
        "app.routes.catalog_client.get_book",
        side_effect=[BOOK, another_book],
    ) as mock_get:

        first = client.get("/info/2")
        second = client.get("/info/3")

        assert first.headers["X-Cache"] == "MISS"
        assert second.headers["X-Cache"] == "MISS"

        assert first.get_json() == BOOK
        assert second.get_json() == another_book

        assert client.get("/info/2").get_json() == BOOK
        assert client.get("/info/3").get_json() == another_book

        assert mock_get.call_count == 2


def test_successful_lookup_is_stored(app, client):
    with patch(
        "app.routes.catalog_client.get_book",
        return_value=BOOK,
    ):
        response = client.get("/info/2")

        assert response.status_code == 200

    cache = app.extensions["book_cache"]

    assert cache.get(2) == BOOK


def test_missing_book_is_not_cached(app, client):
    with patch(
        "app.routes.catalog_client.get_book",
        side_effect=catalog_client.BookNotFound(
            "Book not found"
        ),
    ) as mock_get:

        first = client.get("/info/999")
        second = client.get("/info/999")

        assert first.status_code == 404
        assert second.status_code == 404

        assert mock_get.call_count == 2

    assert app.extensions["book_cache"].size() == 0


def test_unavailable_catalog_is_not_cached(app, client):
    with patch(
        "app.routes.catalog_client.get_book",
        side_effect=catalog_client.CatalogUnavailable(
            "Catalog unavailable"
        ),
    ) as mock_get:

        first = client.get("/info/2")
        second = client.get("/info/2")

        assert first.status_code == 503
        assert second.status_code == 503

        assert mock_get.call_count == 2

    assert app.extensions["book_cache"].size() == 0


def test_cache_can_be_disabled():
    app = create_app({
        "TESTING": True,
        "CACHE_ENABLED": False,
    })

    client = app.test_client()

    with patch(
        "app.routes.catalog_client.get_book",
        return_value=BOOK,
    ) as mock_get:

        first = client.get("/info/2")
        second = client.get("/info/2")

        assert first.status_code == 200
        assert second.status_code == 200

        assert first.headers["X-Cache"] == "DISABLED"
        assert second.headers["X-Cache"] == "DISABLED"

        assert mock_get.call_count == 2

    assert app.extensions["book_cache"].size() == 0


def test_search_does_not_use_lookup_cache(app, client):
    with patch(
        "app.routes.catalog_client.search_books",
        return_value=[],
    ) as mock_search:

        first = client.get("/search/distributed")
        second = client.get("/search/distributed")

        assert first.status_code == 200
        assert second.status_code == 200

        assert mock_search.call_count == 2

    assert app.extensions["book_cache"].size() == 0


def test_purchase_does_not_use_lookup_cache(app, client):
    result = {"message": "Purchase successful"}

    with patch(
        "app.routes.order_client.purchase_book",
        return_value=result,
    ) as mock_purchase:

        first = client.post("/purchase/2")
        second = client.post("/purchase/2")

        assert first.status_code == 201
        assert second.status_code == 201

        assert mock_purchase.call_count == 2

    assert app.extensions["book_cache"].size() == 0


def test_cache_is_independent_between_apps():
    app1 = create_app({
        "TESTING": True,
        "CACHE_ENABLED": True,
    })

    app2 = create_app({
        "TESTING": True,
        "CACHE_ENABLED": True,
    })

    app1.extensions["book_cache"].put(2, BOOK)

    assert app1.extensions["book_cache"].get(2) == BOOK
    assert app2.extensions["book_cache"].get(2) is None