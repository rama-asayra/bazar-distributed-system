"""Unit tests for the Catalog write forwarding client."""

from unittest.mock import Mock, patch

import pytest
import requests

from app.write_client import (
    WriteForwardingError,
    forward_write,
)


PRIMARY_URL = "http://catalog-1:5001"
ENDPOINT = "/update/price/2"
DATA = {"price": 65}


def make_response(status_code, data):
    response = Mock()
    response.status_code = status_code
    response.json.return_value = data

    return response


def test_forward_write_success():
    result = {"message": "Price updated"}

    with patch(
        "app.write_client.requests.put"
    ) as mock_put:

        mock_put.return_value = make_response(
            200, result
        )

        body, status = forward_write(
            PRIMARY_URL,
            ENDPOINT,
            DATA,
            timeout=3,
        )

        assert status == 200
        assert body == result

        mock_put.assert_called_once_with(
            f"{PRIMARY_URL}{ENDPOINT}",
            json=DATA,
            timeout=3,
        )


def test_missing_primary_url():
    with pytest.raises(WriteForwardingError):
        forward_write("", ENDPOINT, DATA)


@pytest.mark.parametrize(
    "status_code", [400, 404, 409, 500, 503]
)
def test_forward_primary_error(status_code):
    result = {"error": "primary_error"}

    with patch(
        "app.write_client.requests.put"
    ) as mock_put:

        mock_put.return_value = make_response(
            status_code, result
        )

        body, status = forward_write(
            PRIMARY_URL,
            ENDPOINT,
            DATA,
        )

        assert status == status_code
        assert body == result


def test_primary_connection_error():
    with patch(
        "app.write_client.requests.put",
        side_effect=requests.ConnectionError,
    ):
        with pytest.raises(WriteForwardingError):
            forward_write(
                PRIMARY_URL, ENDPOINT, DATA
            )


def test_primary_timeout_does_not_retry():
    with patch(
        "app.write_client.requests.put",
        side_effect=requests.Timeout,
    ) as mock_put:

        with pytest.raises(WriteForwardingError):
            forward_write(
                PRIMARY_URL, ENDPOINT, DATA
            )

        assert mock_put.call_count == 1


def test_invalid_primary_json():
    response = make_response(200, None)

    response.json.side_effect = ValueError(
        "Invalid JSON"
    )

    with patch(
        "app.write_client.requests.put",
        return_value=response,
    ):
        with pytest.raises(WriteForwardingError):
            forward_write(
                PRIMARY_URL, ENDPOINT, DATA
            )