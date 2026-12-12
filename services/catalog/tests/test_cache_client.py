from unittest.mock import Mock, patch

import pytest
import requests

from app.cache_client import (
    CacheInvalidationError,
    invalidate_book,
    release_book,
)


FRONTEND_URL = "http://frontend:5000"


def make_response(status_code, data):

    response = Mock()
    response.status_code = status_code
    response.json.return_value = data

    return response


def test_invalidate_book_success():

    response = make_response(
        200,
        {
            "status": "invalidated",
            "book_id": 5,
        },
    )

    with patch(
        "app.cache_client.requests.post",
        return_value=response,
    ) as post:

        result = invalidate_book(
            FRONTEND_URL, 5, 3
        )

    assert result["status"] == "invalidated"

    post.assert_called_once_with(
        f"{FRONTEND_URL}/internal/cache/invalidate",
        json={"book_id": 5},
        timeout=3,
    )


def test_release_book_success():

    response = make_response(
        200,
        {
            "status": "released",
            "book_id": 5,
        },
    )

    with patch(
        "app.cache_client.requests.post",
        return_value=response,
    ) as post:

        result = release_book(
            FRONTEND_URL, 5, 3
        )

    assert result["status"] == "released"

    post.assert_called_once_with(
        f"{FRONTEND_URL}/internal/cache/release",
        json={"book_id": 5},
        timeout=3,
    )


def test_missing_frontend_url():

    with patch(
        "app.cache_client.requests.post"
    ) as post:

        with pytest.raises(CacheInvalidationError):

            invalidate_book("", 5)

    post.assert_not_called()


def test_frontend_connection_failure():

    with patch(
        "app.cache_client.requests.post",
        side_effect=requests.ConnectionError,
    ):

        with pytest.raises(CacheInvalidationError):

            invalidate_book(FRONTEND_URL, 5)


def test_frontend_timeout():

    with patch(
        "app.cache_client.requests.post",
        side_effect=requests.Timeout,
    ) as post:

        with pytest.raises(CacheInvalidationError):

            invalidate_book(FRONTEND_URL, 5)

    assert post.call_count == 1


@pytest.mark.parametrize(
    "status_code",
    [400, 404, 500, 503],
)
def test_frontend_http_errors(status_code):

    response = make_response(
        status_code,
        {"error": "failed"},
    )

    with patch(
        "app.cache_client.requests.post",
        return_value=response,
    ):

        with pytest.raises(CacheInvalidationError):

            invalidate_book(FRONTEND_URL, 5)


def test_invalid_json():

    response = Mock()
    response.status_code = 200
    response.json.side_effect = ValueError

    with patch(
        "app.cache_client.requests.post",
        return_value=response,
    ):

        with pytest.raises(CacheInvalidationError):

            invalidate_book(FRONTEND_URL, 5)


def test_invalid_acknowledgment():

    response = make_response(
        200,
        {
            "status": "unknown",
            "book_id": 5,
        },
    )

    with patch(
        "app.cache_client.requests.post",
        return_value=response,
    ):

        with pytest.raises(CacheInvalidationError):

            invalidate_book(FRONTEND_URL, 5)


def test_wrong_book_id():

    response = make_response(
        200,
        {
            "status": "invalidated",
            "book_id": 7,
        },
    )

    with patch(
        "app.cache_client.requests.post",
        return_value=response,
    ):

        with pytest.raises(CacheInvalidationError):

            invalidate_book(FRONTEND_URL, 5)


def test_release_failure():

    with patch(
        "app.cache_client.requests.post",
        side_effect=requests.ConnectionError,
    ):

        with pytest.raises(CacheInvalidationError):

            release_book(FRONTEND_URL, 5)