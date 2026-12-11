"""Tests for Order purchase forwarding client."""

from unittest.mock import Mock, patch

import pytest
import requests

from app.purchase_client import (
    PurchaseForwardingError,
    forward_purchase,
)


PRIMARY_URL = "http://order-1:5002"

PURCHASE_RESULT = {
    "message": "bought book RPCs for Noobs",
    "order": {
        "id": 1,
        "item_id": 2,
        "title": "RPCs for Noobs",
    },
}


def make_response(status_code, data):
    response = Mock()
    response.status_code = status_code
    response.json.return_value = data
    return response


def test_forward_purchase_success():
    with patch(
        "app.purchase_client.requests.post",
        return_value=make_response(
            201, PURCHASE_RESULT
        ),
    ) as mock_post:

        result, status = forward_purchase(
            PRIMARY_URL, 2, timeout=15
        )

        assert status == 201
        assert result == PURCHASE_RESULT

        mock_post.assert_called_once_with(
            f"{PRIMARY_URL}/purchase/2",
            timeout=15,
        )


def test_missing_primary_url():
    with patch(
        "app.purchase_client.requests.post"
    ) as mock_post:

        with pytest.raises(PurchaseForwardingError):
            forward_purchase("", 2)

        mock_post.assert_not_called()


@pytest.mark.parametrize(
    "status_code",
    [400, 404, 409, 500, 503],
)
def test_forward_preserves_error_response(status_code):
    error = {"error": "Purchase failed"}

    with patch(
        "app.purchase_client.requests.post",
        return_value=make_response(
            status_code, error
        ),
    ):

        result, status = forward_purchase(
            PRIMARY_URL, 2
        )

        assert status == status_code
        assert result == error


def test_primary_connection_failure():
    with patch(
        "app.purchase_client.requests.post",
        side_effect=requests.ConnectionError,
    ):

        with pytest.raises(
            PurchaseForwardingError,
            match="unavailable",
        ):
            forward_purchase(PRIMARY_URL, 2)


def test_purchase_timeout_does_not_retry():
    with patch(
        "app.purchase_client.requests.post",
        side_effect=requests.Timeout,
    ) as mock_post:

        with pytest.raises(PurchaseForwardingError):
            forward_purchase(PRIMARY_URL, 2)

        assert mock_post.call_count == 1


def test_invalid_primary_response():
    response = Mock()
    response.status_code = 201
    response.json.side_effect = ValueError

    with patch(
        "app.purchase_client.requests.post",
        return_value=response,
    ):

        with pytest.raises(
            PurchaseForwardingError,
            match="Invalid response",
        ):
            forward_purchase(PRIMARY_URL, 2)