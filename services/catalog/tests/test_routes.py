"""Automated tests for the Catalog REST API routes.

These tests exercise the Catalog service through Flask's HTTP test client.
Each test uses an isolated temporary SQLite database so API tests do not
modify the real Catalog database.

The tests verify HTTP status codes, JSON response structures, and endpoint
behavior from the perspective of a Catalog API client.
"""

import pytest

from app import create_app


# ---------------------------------------------------------------------------
# Test application setup
# ---------------------------------------------------------------------------

@pytest.fixture
def app(tmp_path):
    """Create an isolated Catalog Flask application for each test."""
    db_path = tmp_path / "catalog_api_test.db"

    application = create_app(
        {
            "TESTING": True,
            "DATABASE_PATH": str(db_path),
            "LOG_LEVEL": "WARNING",
        }
    )

    return application


@pytest.fixture
def client(app):
    """Create an HTTP test client for the Catalog application."""
    return app.test_client()

# ---------------------------------------------------------------------------
# Search API tests
# ---------------------------------------------------------------------------

def test_search_returns_matching_books(client):
    """Verify that searching a valid topic returns the expected books."""
    response = client.get("/search/distributed%20systems")

    assert response.status_code == 200
    assert response.get_json() == [
        {
            "id": 1,
            "title": "How to get a good grade in DOS in 40 minutes a day",
        },
        {
            "id": 2,
            "title": "RPCs for Noobs",
        },
    ]


def test_search_is_case_insensitive(client):
    """Verify that topic searches are case-insensitive through the REST API."""
    response = client.get("/search/DISTRIBUTED%20SYSTEMS")

    assert response.status_code == 200
    assert [book["id"] for book in response.get_json()] == [1, 2]


def test_search_returns_empty_array_for_unknown_topic(client):
    """Verify that a valid topic with no matching books returns an empty array."""
    response = client.get("/search/unknown%20topic")

    assert response.status_code == 200
    assert response.get_json() == []

# ---------------------------------------------------------------------------
# Book Info API tests
# ---------------------------------------------------------------------------

def test_info_returns_book_details(client):
    """Verify that requesting an existing item returns its catalog details."""
    response = client.get("/info/2")

    assert response.status_code == 200
    assert response.get_json() == {
        "title": "RPCs for Noobs",
        "quantity": 5,
        "price": 50.0,
    }


def test_info_returns_not_found_for_missing_book(client):
    """Verify that requesting a nonexistent item returns HTTP 404."""
    response = client.get("/info/999")

    assert response.status_code == 404
    assert response.get_json() == {
        "error": "book_not_found",
        "message": "Book with item ID 999 was not found.",
    }

# ---------------------------------------------------------------------------
# Price Update API tests
# ---------------------------------------------------------------------------

def test_update_price_changes_book_price(client):
    """Verify that a valid price update changes the stored book price."""
    response = client.put(
        "/update/price/2",
        json={"price": 55.0},
    )

    assert response.status_code == 200
    assert response.get_json() == {
        "title": "RPCs for Noobs",
        "quantity": 5,
        "price": 55.0,
    }

    # Verify that the update was persisted and is visible through the Info API.
    info_response = client.get("/info/2")

    assert info_response.status_code == 200
    assert info_response.get_json()["price"] == 55.0


def test_update_price_returns_not_found_for_missing_book(client):
    """Verify that updating a nonexistent book returns HTTP 404."""
    response = client.put(
        "/update/price/999",
        json={"price": 55.0},
    )

    assert response.status_code == 404
    assert response.get_json() == {
        "error": "book_not_found",
        "message": "Book with item ID 999 was not found.",
    }


def test_update_price_rejects_missing_price(client):
    """Verify that a request without a price value returns HTTP 400."""
    response = client.put(
        "/update/price/2",
        json={},
    )

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "invalid_request",
        "message": "Request body must contain a price.",
    }


def test_update_price_rejects_negative_price(client):
    """Verify that a negative book price is rejected."""
    response = client.put(
        "/update/price/2",
        json={"price": -1},
    )

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "invalid_price",
        "message": "Price must be a non-negative number.",
    }


def test_update_price_rejects_non_numeric_price(client):
    """Verify that a non-numeric book price is rejected."""
    response = client.put(
        "/update/price/2",
        json={"price": "fifty"},
    )

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "invalid_price",
        "message": "Price must be a non-negative number.",
    }

# ---------------------------------------------------------------------------
# Stock Increase API tests
# ---------------------------------------------------------------------------

def test_increase_stock_changes_book_quantity(client):
    """Verify that a valid stock increase changes the stored quantity."""
    response = client.put(
        "/update/stock/increase/2",
        json={"amount": 3},
    )

    assert response.status_code == 200
    assert response.get_json() == {
        "title": "RPCs for Noobs",
        "quantity": 8,
        "price": 50.0,
    }

    # Verify that the new quantity was persisted and is visible through
    # the Info API after the stock update.
    info_response = client.get("/info/2")

    assert info_response.status_code == 200
    assert info_response.get_json()["quantity"] == 8


def test_increase_stock_returns_not_found_for_missing_book(client):
    """Verify that increasing stock for a nonexistent book returns HTTP 404."""
    response = client.put(
        "/update/stock/increase/999",
        json={"amount": 3},
    )

    assert response.status_code == 404
    assert response.get_json() == {
        "error": "book_not_found",
        "message": "Book with item ID 999 was not found.",
    }


def test_increase_stock_rejects_missing_amount(client):
    """Verify that a request without an amount value returns HTTP 400."""
    response = client.put(
        "/update/stock/increase/2",
        json={},
    )

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "invalid_request",
        "message": "Request body must contain an amount.",
    }


def test_increase_stock_rejects_zero_amount(client):
    """Verify that a zero stock increase amount is rejected."""
    response = client.put(
        "/update/stock/increase/2",
        json={"amount": 0},
    )

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "invalid_amount",
        "message": "Amount must be a positive integer.",
    }


def test_increase_stock_rejects_negative_amount(client):
    """Verify that a negative stock increase amount is rejected."""
    response = client.put(
        "/update/stock/increase/2",
        json={"amount": -1},
    )

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "invalid_amount",
        "message": "Amount must be a positive integer.",
    }


def test_increase_stock_rejects_non_integer_amount(client):
    """Verify that a non-integer stock increase amount is rejected."""
    response = client.put(
        "/update/stock/increase/2",
        json={"amount": 2.5},
    )

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "invalid_amount",
        "message": "Amount must be a positive integer.",
    }

# ---------------------------------------------------------------------------
# Stock Decrease API tests
# ---------------------------------------------------------------------------

def test_decrease_stock_changes_book_quantity(client):
    """Verify that a valid stock decrease changes the stored quantity."""
    response = client.put(
        "/update/stock/decrease/2",
        json={"amount": 2},
    )

    assert response.status_code == 200
    assert response.get_json() == {
        "title": "RPCs for Noobs",
        "quantity": 3,
        "price": 50.0,
    }

    # Verify that the new quantity was persisted and is visible through
    # the Info API after the stock update.
    info_response = client.get("/info/2")

    assert info_response.status_code == 200
    assert info_response.get_json()["quantity"] == 3


def test_decrease_stock_returns_not_found_for_missing_book(client):
    """Verify that decreasing stock for a nonexistent book returns HTTP 404."""
    response = client.put(
        "/update/stock/decrease/999",
        json={"amount": 1},
    )

    assert response.status_code == 404
    assert response.get_json() == {
        "error": "book_not_found",
        "message": "Book with item ID 999 was not found.",
    }


def test_decrease_stock_rejects_missing_amount(client):
    """Verify that a request without an amount value returns HTTP 400."""
    response = client.put(
        "/update/stock/decrease/2",
        json={},
    )

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "invalid_request",
        "message": "Request body must contain an amount.",
    }


def test_decrease_stock_rejects_zero_amount(client):
    """Verify that a zero stock decrease amount is rejected."""
    response = client.put(
        "/update/stock/decrease/2",
        json={"amount": 0},
    )

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "invalid_amount",
        "message": "Amount must be a positive integer.",
    }


def test_decrease_stock_rejects_negative_amount(client):
    """Verify that a negative stock decrease amount is rejected."""
    response = client.put(
        "/update/stock/decrease/2",
        json={"amount": -1},
    )

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "invalid_amount",
        "message": "Amount must be a positive integer.",
    }


def test_decrease_stock_rejects_non_integer_amount(client):
    """Verify that a non-integer stock decrease amount is rejected."""
    response = client.put(
        "/update/stock/decrease/2",
        json={"amount": 1.5},
    )

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "invalid_amount",
        "message": "Amount must be a positive integer.",
    }


def test_decrease_stock_rejects_insufficient_stock_without_changing_quantity(client):
    """Verify that insufficient stock returns HTTP 409 without modifying stock."""
    response = client.put(
        "/update/stock/decrease/2",
        json={"amount": 6},
    )

    assert response.status_code == 409
    assert response.get_json() == {
        "error": "insufficient_stock",
        "message": "Insufficient stock for item ID 2.",
    }

    # Verify that the failed decrease did not modify the stored quantity.
    info_response = client.get("/info/2")

    assert info_response.status_code == 200
    assert info_response.get_json()["quantity"] == 5
