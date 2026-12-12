"""Tests for the Order REST replication client."""

from unittest.mock import Mock, patch

import pytest
import requests

from app.replication_client import (
    ReplicationError,
    send_snapshot,
)


PEER_URL = "http://order-2:5002"

ORDERS = [
    {
        "id": 1,
        "item_id": 2,
        "title": "RPCs for Noobs",
        "created_at": "2026-12-11T10:00:00+00:00",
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
        "order_count": 1,
    }

    with patch(
        "app.replication_client.requests.post",
        return_value=make_response(
            200, acknowledgment
        ),
    ) as mock_post:

        result = send_snapshot(
            PEER_URL, ORDERS, timeout=3
        )

        assert result == acknowledgment

        mock_post.assert_called_once_with(
            f"{PEER_URL}/internal/snapshot",
            json={"orders": ORDERS},
            timeout=3,
        )


def test_missing_peer_url():
    with patch(
        "app.replication_client.requests.post"
    ) as mock_post:

        with pytest.raises(ReplicationError):
            send_snapshot("", ORDERS)

        mock_post.assert_not_called()


def test_backup_connection_failure():
    with patch(
        "app.replication_client.requests.post",
        side_effect=requests.ConnectionError,
    ):

        with pytest.raises(
            ReplicationError,
            match="unavailable",
        ):
            send_snapshot(PEER_URL, ORDERS)


def test_backup_timeout():
    with patch(
        "app.replication_client.requests.post",
        side_effect=requests.Timeout,
    ) as mock_post:

        with pytest.raises(ReplicationError):
            send_snapshot(PEER_URL, ORDERS)

        assert mock_post.call_count == 1


@pytest.mark.parametrize(
    "status_code",
    [400, 403, 500, 503],
)
def test_backup_http_error(status_code):
    with patch(
        "app.replication_client.requests.post",
        return_value=make_response(status_code),
    ):

        with pytest.raises(
            ReplicationError,
            match=f"HTTP {status_code}",
        ):
            send_snapshot(PEER_URL, ORDERS)


def test_invalid_json_response():
    response = Mock()
    response.status_code = 200
    response.json.side_effect = ValueError

    with patch(
        "app.replication_client.requests.post",
        return_value=response,
    ):

        with pytest.raises(
            ReplicationError,
            match="Invalid JSON",
        ):
            send_snapshot(PEER_URL, ORDERS)


def test_invalid_acknowledgment():
    with patch(
        "app.replication_client.requests.post",
        return_value=make_response(
            200,
            {
                "status": "failed",
                "order_count": 1,
            },
        ),
    ):

        with pytest.raises(
            ReplicationError,
            match="Invalid synchronization",
        ):
            send_snapshot(PEER_URL, ORDERS)


def test_incorrect_order_count():
    with patch(
        "app.replication_client.requests.post",
        return_value=make_response(
            200,
            {
                "status": "synchronized",
                "order_count": 99,
            },
        ),
    ):

        with pytest.raises(
            ReplicationError,
            match="Invalid synchronization",
        ):
            send_snapshot(PEER_URL, ORDERS)