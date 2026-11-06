
"""Unit tests for the Frontend REST API routes."""

from unittest.mock import patch

import pytest

from app import create_app
from app.clients import catalog_client, order_client


@pytest.fixture
def client():
    """Create an isolated Flask test client."""

    app = create_app()
    app.config["TESTING"] = True

    with app.test_client() as test_client:
        yield test_client


def test_health_endpoint(client):
    """Verify that the Frontend health endpoint works."""

    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json() == {
        "status": "ok",
        "service": "frontend",
    }


def test_search_success(client):
    """Verify that search requests return Catalog results."""

    books = [{"title": "RPCs for Noobs", "price": 50.0}]

    with patch.object(
        catalog_client, "search_books", return_value=books
    ) as mock_search:
        response = client.get("/search/distributed")

    assert response.status_code == 200
    assert response.get_json() == books
    mock_search.assert_called_once_with("distributed")


def test_search_catalog_unavailable(client):
    """Verify HTTP 503 when Catalog is unavailable."""

    with patch.object(
        catalog_client,
        "search_books",
        side_effect=catalog_client.CatalogUnavailable(
            "Catalog service is unavailable"
        ),
    ):
        response = client.get("/search/distributed")

    assert response.status_code == 503
    assert "error" in response.get_json()


def test_info_success(client):
    """Verify that book information is returned."""

    book = {
        "title": "RPCs for Noobs",
        "price": 50.0,
        "quantity": 3,
    }

    with patch.object(
        catalog_client, "get_book", return_value=book
    ) as mock_info:
        response = client.get("/info/2")

    assert response.status_code == 200
    assert response.get_json() == book
    mock_info.assert_called_once_with(2)


def test_info_book_not_found(client):
    """Verify HTTP 404 for a missing book."""

    with patch.object(
        catalog_client,
        "get_book",
        side_effect=catalog_client.BookNotFound(
            "Book not found"
        ),
    ):
        response = client.get("/info/999")

    assert response.status_code == 404
    assert "error" in response.get_json()


def test_info_catalog_unavailable(client):
    """Verify HTTP 503 when Catalog is unavailable."""

    with patch.object(
        catalog_client,
        "get_book",
        side_effect=catalog_client.CatalogUnavailable(
            "Catalog service is unavailable"
        ),
    ):
        response = client.get("/info/2")

    assert response.status_code == 503
    assert "error" in response.get_json()


def test_purchase_success(client):
    """Verify that a successful purchase returns HTTP 201."""

    result = {
        "message": "bought book RPCs for Noobs",
        "order": {
            "id": 1,
            "item_id": 2,
            "title": "RPCs for Noobs",
        },
    }

    with patch.object(
        order_client, "purchase_book", return_value=result
    ) as mock_purchase:
        response = client.post("/purchase/2")

    assert response.status_code == 201
    assert response.get_json() == result
    mock_purchase.assert_called_once_with(2)


def test_purchase_book_not_found(client):
    """Verify HTTP 404 when the book does not exist."""

    with patch.object(
        order_client,
        "purchase_book",
        side_effect=order_client.BookNotFound(
            "Book not found"
        ),
    ):
        response = client.post("/purchase/999")

    assert response.status_code == 404
    assert "error" in response.get_json()


def test_purchase_out_of_stock(client):
    """Verify HTTP 409 when stock is unavailable."""

    with patch.object(
        order_client,
        "purchase_book",
        side_effect=order_client.OutOfStock(
            "Book is out of stock"
        ),
    ):
        response = client.post("/purchase/2")

    assert response.status_code == 409
    assert "error" in response.get_json()


def test_purchase_order_unavailable(client):
    """Verify HTTP 503 when Order is unavailable."""

    with patch.object(
        order_client,
        "purchase_book",
        side_effect=order_client.OrderUnavailable(
            "Order service is unavailable"
        ),
    ):
        response = client.post("/purchase/2")

    assert response.status_code == 503
    assert "error" in response.get_json()


def test_unsupported_http_methods(client):
    """Verify that unsupported HTTP methods are rejected."""

    assert client.post("/search/distributed").status_code == 405
    assert client.post("/info/2").status_code == 405
    assert client.get("/purchase/2").status_code == 405
