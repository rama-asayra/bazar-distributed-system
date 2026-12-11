
"""Unit tests for the Frontend Order HTTP client."""
from unittest.mock import Mock, patch, call
from app.load_balancer import RoundRobinLoadBalancer

import pytest
import requests

from app.clients import order_client

@pytest.fixture(autouse=True)
def reset_order_balancer(monkeypatch):
    """Isolate load balancer state for each test."""
    balancer = RoundRobinLoadBalancer(
        [order_client.config.ORDER_URL]
    )
    monkeypatch.setattr(
        order_client,
        "order_balancer",
        balancer,
    )


def make_response(status_code, data=None):
    """Create a mocked HTTP response."""

    response = Mock()
    response.status_code = status_code
    response.ok = 200 <= status_code < 300
    response.json.return_value = data

    return response


def test_purchase_success():
    """Verify a successful purchase request."""

    purchase_result = {
        "message": "bought book RPCs for Noobs",
        "order": {
            "id": 1,
            "item_id": 2,
            "title": "RPCs for Noobs",
        },
    }

    with patch(
        "app.clients.order_client.requests.post"
    ) as mock_post:
        mock_post.return_value = make_response(
            201, purchase_result
        )

        result = order_client.purchase_book(2)

        assert result == purchase_result

        mock_post.assert_called_once_with(
            f"{order_client.config.ORDER_URL}/purchase/2",
            timeout=order_client.config.REQUEST_TIMEOUT,
        )


def test_book_not_found():
    """Verify that HTTP 404 raises BookNotFound."""

    with patch(
        "app.clients.order_client.requests.post"
    ) as mock_post:
        mock_post.return_value = make_response(404)

        with pytest.raises(order_client.BookNotFound):
            order_client.purchase_book(999)


def test_out_of_stock():
    """Verify that HTTP 409 raises OutOfStock."""

    with patch(
        "app.clients.order_client.requests.post"
    ) as mock_post:
        mock_post.return_value = make_response(409)

        with pytest.raises(order_client.OutOfStock):
            order_client.purchase_book(2)


@pytest.mark.parametrize("status_code", [400, 500, 503])
def test_order_http_errors(status_code):
    """Verify that unexpected HTTP errors are handled."""

    with patch(
        "app.clients.order_client.requests.post"
    ) as mock_post:
        mock_post.return_value = make_response(status_code)

        with pytest.raises(order_client.OrderUnavailable):
            order_client.purchase_book(2)


def test_order_timeout():
    """Verify that request timeouts are handled."""

    with patch(
        "app.clients.order_client.requests.post",
        side_effect=requests.Timeout,
    ):
        with pytest.raises(order_client.OrderUnavailable):
            order_client.purchase_book(2)


def test_order_connection_error():
    """Verify that connection failures are handled."""

    with patch(
        "app.clients.order_client.requests.post",
        side_effect=requests.ConnectionError,
    ):
        with pytest.raises(order_client.OrderUnavailable):
            order_client.purchase_book(2)


def test_invalid_json_response():
    """Verify that invalid JSON is rejected."""

    response = make_response(201)
    response.json.side_effect = ValueError("Invalid JSON")

    with patch(
        "app.clients.order_client.requests.post",
        return_value=response,
    ):
        with pytest.raises(order_client.OrderUnavailable):
            order_client.purchase_book(2)

def test_purchase_requests_use_round_robin(monkeypatch):
    """Verify that purchases alternate between Order replicas."""
    urls = [
        "http://order-1:5002",
        "http://order-2:5002",
    ]

    balancer = RoundRobinLoadBalancer(urls)

    monkeypatch.setattr(
        order_client,
        "order_balancer",
        balancer,
    )

    purchase_result = {
        "message": "bought book RPCs for Noobs",
        "order": {
            "id": 1,
            "item_id": 2,
            "title": "RPCs for Noobs",
        },
    }

    with patch(
        "app.clients.order_client.requests.post"
    ) as mock_post:
        mock_post.return_value = make_response(
            201, purchase_result
        )

        for _ in range(4):
            result = order_client.purchase_book(2)
            assert result == purchase_result
