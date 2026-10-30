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