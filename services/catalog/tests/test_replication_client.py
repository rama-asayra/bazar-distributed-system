"""Unit tests for the Catalog replication HTTP client."""

from unittest.mock import Mock, patch

import pytest
import requests

from app.replication_client import (
    ReplicationError,
    send_snapshot,
)


PEER_URL = "http://catalog-2:5001"

BOOKS = [
    {
        "id": 2,
        "title": "RPCs for Noobs",
        "topic": "distributed systems",
        "quantity": 3,
        "price": 50.0,
    }
]


def make_response(status_code, data=None):
    response = Mock()
    response.status_code = status_code
    response.json.return_value = data

    return response


def test_send_snapshot_success():
    acknowledgment = {
        "status": "synchronized",
        "book_count": 1,
    }

    with patch(
        "app.replication_client.requests.post"
    ) as mock_post:

        mock_post.return_value = make_response(
            200,
            acknowledgment,
        )

        result = send_snapshot(
            PEER_URL,
            BOOKS,
            timeout=3,
        )

        assert result == acknowledgment

        mock_post.assert_called_once_with(
            f"{PEER_URL}/internal/snapshot",
            json={"books": BOOKS},
            timeout=3,
        )


def test_missing_peer_url():
    with pytest.raises(ReplicationError):
        send_snapshot("", BOOKS)


def test_backup_connection_error():
    with patch(
        "app.replication_client.requests.post",
        side_effect=requests.ConnectionError,
    ):
        with pytest.raises(ReplicationError):
            send_snapshot(PEER_URL, BOOKS)


def test_backup_timeout():
    with patch(
        "app.replication_client.requests.post",
        side_effect=requests.Timeout,
    ):
        with pytest.raises(ReplicationError):
            send_snapshot(PEER_URL, BOOKS)


@pytest.mark.parametrize("status_code", [400, 403, 500, 503])
def test_backup_http_error(status_code):
    with patch(
        "app.replication_client.requests.post"
    ) as mock_post:

        mock_post.return_value = make_response(
            status_code
        )

        with pytest.raises(ReplicationError):
            send_snapshot(PEER_URL, BOOKS)


def test_invalid_json_response():
    response = make_response(200)

    response.json.side_effect = ValueError(
        "Invalid JSON"
    )

    with patch(
        "app.replication_client.requests.post",
        return_value=response,
    ):
        with pytest.raises(ReplicationError):
            send_snapshot(PEER_URL, BOOKS)


def test_invalid_acknowledgment():
    with patch(
        "app.replication_client.requests.post"
    ) as mock_post:

        mock_post.return_value = make_response(
            200,
            {
                "status": "failed",
                "book_count": 1,
            },
        )

        with pytest.raises(ReplicationError):
            send_snapshot(PEER_URL, BOOKS)


def test_incorrect_book_count():
    with patch(
        "app.replication_client.requests.post"
    ) as mock_post:

        mock_post.return_value = make_response(
            200,
            {
                "status": "synchronized",
                "book_count": 0,
            },
        )

        with pytest.raises(ReplicationError):
            send_snapshot(PEER_URL, BOOKS)