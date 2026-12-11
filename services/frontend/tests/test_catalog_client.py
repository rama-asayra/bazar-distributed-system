
"""Unit tests for the Frontend Catalog HTTP client."""

from unittest.mock import Mock, patch, call

import pytest
import requests

from app.clients import catalog_client
from app.load_balancer import RoundRobinLoadBalancer


@pytest.fixture(autouse=True)
def reset_catalog_balancer(monkeypatch):
    """Isolate the load balancer state for each test."""
    balancer = RoundRobinLoadBalancer(
        [catalog_client.config.CATALOG_URL]
    )
    monkeypatch.setattr(
        catalog_client,
        "catalog_balancer",
        balancer,
    )


def make_response(status_code, data=None):
    """Create a mocked HTTP response."""
    response = Mock()
    response.status_code = status_code
    response.ok = 200 <= status_code < 300
    response.json.return_value = data

    return response


def test_search_books_success():
    """Verify that search requests use the Catalog API."""
    books = [
        {"title": "RPCs for Noobs", "price": 50.0}
    ]

    with patch(
        "app.clients.catalog_client.requests.get"
    ) as mock_get:
        mock_get.return_value = make_response(200, books)

        result = catalog_client.search_books("distributed")

        assert result == books

        mock_get.assert_called_once_with(
            f"{catalog_client.config.CATALOG_URL}/search/distributed",
            timeout=catalog_client.config.REQUEST_TIMEOUT,
        )


def test_get_book_success():
    """Verify that book information is retrieved correctly."""
    book = {
        "title": "RPCs for Noobs",
        "price": 50.0,
        "quantity": 3,
    }

    with patch(
        "app.clients.catalog_client.requests.get"
    ) as mock_get:
        mock_get.return_value = make_response(200, book)

        result = catalog_client.get_book(2)

        assert result == book

        mock_get.assert_called_once_with(
            f"{catalog_client.config.CATALOG_URL}/info/2",
            timeout=catalog_client.config.REQUEST_TIMEOUT,
        )


def test_book_not_found():
    """Verify that HTTP 404 raises BookNotFound."""
    with patch(
        "app.clients.catalog_client.requests.get"
    ) as mock_get:
        mock_get.return_value = make_response(404)

        with pytest.raises(catalog_client.BookNotFound):
            catalog_client.get_book(999)


@pytest.mark.parametrize("status_code", [400, 500, 503])
def test_catalog_http_errors(status_code):
    """Verify that unexpected HTTP errors are handled."""
    with patch(
        "app.clients.catalog_client.requests.get"
    ) as mock_get:
        mock_get.return_value = make_response(status_code)

        with pytest.raises(catalog_client.CatalogUnavailable):
            catalog_client.get_book(2)


def test_catalog_timeout():
    """Verify that network timeouts are handled."""
    with patch(
        "app.clients.catalog_client.requests.get",
        side_effect=requests.Timeout,
    ):
        with pytest.raises(catalog_client.CatalogUnavailable):
            catalog_client.search_books("distributed")


def test_catalog_connection_error():
    """Verify that connection failures are handled."""
    with patch(
        "app.clients.catalog_client.requests.get",
        side_effect=requests.ConnectionError,
    ):
        with pytest.raises(catalog_client.CatalogUnavailable):
            catalog_client.get_book(2)


def test_invalid_json_response():
    """Verify that invalid JSON is rejected."""
    response = make_response(200)
    response.json.side_effect = ValueError("Invalid JSON")

    with patch(
        "app.clients.catalog_client.requests.get",
        return_value=response,
    ):
        with pytest.raises(catalog_client.CatalogUnavailable):
            catalog_client.get_book(2)


def test_catalog_requests_use_round_robin(monkeypatch):
    """Verify that Catalog requests alternate between replicas."""
    urls = [
        "http://catalog-1:5001",
        "http://catalog-2:5001",
    ]

    balancer = RoundRobinLoadBalancer(urls)

    monkeypatch.setattr(
        catalog_client,
        "catalog_balancer",
        balancer,
    )

    book = {
        "title": "RPCs for Noobs",
        "price": 50.0,
        "quantity": 5,
    }

    with patch(
        "app.clients.catalog_client.requests.get"
    ) as mock_get:
        mock_get.return_value = make_response(200, book)

        for _ in range(4):
            result = catalog_client.get_book(2)
            assert result == book

        timeout = catalog_client.config.REQUEST_TIMEOUT

        assert mock_get.call_args_list == [
            call(
                "http://catalog-1:5001/info/2",
                timeout=timeout,
            ),
            call(
                "http://catalog-2:5001/info/2",
                timeout=timeout,
            ),
            call(
                "http://catalog-1:5001/info/2",
                timeout=timeout,
            ),
            call(
                "http://catalog-2:5001/info/2",
                timeout=timeout,
            ),
        ]


def test_search_and_lookup_share_load_balancer(monkeypatch):
    """Verify that search and lookup share Round Robin state."""
    balancer = RoundRobinLoadBalancer([
        "http://catalog-1:5001",
        "http://catalog-2:5001",
    ])

    monkeypatch.setattr(
        catalog_client,
        "catalog_balancer",
        balancer,
    )

    with patch(
        "app.clients.catalog_client.requests.get"
    ) as mock_get:
        mock_get.side_effect = [
            make_response(200, []),
            make_response(200, {
                "title": "RPCs for Noobs",
                "price": 50.0,
                "quantity": 5,
            }),
        ]

        catalog_client.search_books("distributed")
        catalog_client.get_book(2)

        timeout = catalog_client.config.REQUEST_TIMEOUT

        assert mock_get.call_args_list == [
            call(
                "http://catalog-1:5001/search/distributed",
                timeout=timeout,
            ),
            call(
                "http://catalog-2:5001/info/2",
                timeout=timeout,
            ),
        ]
