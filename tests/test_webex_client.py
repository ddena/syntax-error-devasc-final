"""Unit tests for app.webex_client. No real Webex calls are made."""

from unittest.mock import MagicMock, patch

import pytest
import requests

from app.webex_client import WebexClient, WebexError


def fake_response(status, body=None):
    response = MagicMock()
    response.status_code = status
    response.json.return_value = body or {}
    return response


@pytest.fixture
def client():
    return WebexClient("test-token", "test-room")


def test_requires_token_and_room():
    with pytest.raises(WebexError):
        WebexClient("", "room")
    with pytest.raises(WebexError):
        WebexClient("token", "")


@patch("app.webex_client.requests.post")
def test_post_message_success(mock_post, client):
    mock_post.return_value = fake_response(200, {"id": "msg-1"})
    assert client.post_message("**Hello**") == "msg-1"

    _, kwargs = mock_post.call_args
    assert kwargs["headers"]["Authorization"] == "Bearer test-token"
    assert kwargs["json"] == {"roomId": "test-room", "markdown": "**Hello**"}
    assert kwargs["timeout"] == 15


@pytest.mark.parametrize("status, word", [
    (401, "Unauthorized"),
    (403, "Forbidden"),
    (404, "Not found"),
    (429, "rate limit"),
    (500, "Unexpected"),
])
@patch("app.webex_client.requests.post")
def test_http_errors_are_clear(mock_post, client, status, word):
    mock_post.return_value = fake_response(status)
    with pytest.raises(WebexError, match=word):
        client.post_message("hi")


@patch("app.webex_client.requests.post")
def test_network_failure(mock_post, client):
    mock_post.side_effect = requests.exceptions.ConnectionError("no route")
    with pytest.raises(WebexError, match="Could not reach Webex"):
        client.post_message("hi")


def test_empty_message_rejected(client):
    with pytest.raises(WebexError, match="empty"):
        client.post_message("   ")
