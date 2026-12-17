"""Unit tests for app.trello_client. No real Trello calls are made."""

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
import requests

from app.trello_client import TrelloClient, TrelloError, parse_time

LISTS = [
    {"id": "l0", "name": "Members", "cards": [{"name": "Deana Lara M. Ison"}]},
    {"id": "l1", "name": "In Progress", "cards": [{
        "name": "Build Trello client",
        "idMembers": ["m1"],
        "idLabels": ["lb2"],
        "due": "2026-12-17T10:00:00.000Z",
        "dueComplete": False,
        "dateLastActivity": "2026-12-17T08:00:00.000Z",
        "shortUrl": "https://trello.com/c/abc",
    }]},
    {"id": "l2", "name": "Done", "cards": [{"name": "Set up repo", "idMembers": []}]},
]
MEMBERS = [{"id": "m1", "fullName": "Clark Lloyd Quiming"}]
LABELS = [{"id": "lb2", "name": "Sprint 2", "color": "yellow"}]


def fake_response(status, body=None):
    response = MagicMock()
    response.status_code = status
    response.json.return_value = body if body is not None else []
    return response


@pytest.fixture
def client():
    return TrelloClient("key123", "token456", "board789")


def test_requires_all_settings():
    with pytest.raises(TrelloError):
        TrelloClient("key", "", "board")


def test_credentials_sent_in_header_not_url(client):
    assert 'oauth_consumer_key="key123"' in client.headers["Authorization"]
    assert 'oauth_token="token456"' in client.headers["Authorization"]


@patch("app.trello_client.requests.get")
def test_get_lists_calls_board_endpoint(mock_get, client):
    mock_get.return_value = fake_response(200, LISTS)
    assert client.get_lists() == LISTS
    url = mock_get.call_args[0][0]
    params = mock_get.call_args[1]["params"]
    assert url == "https://api.trello.com/1/boards/board789/lists"
    assert params["cards"] == "open"
    assert "key123" not in url and "token456" not in url


@patch("app.trello_client.requests.get")
def test_get_backlog_skips_ignored_lists_and_maps_names(mock_get, client):
    mock_get.side_effect = [
        fake_response(200, MEMBERS),
        fake_response(200, LABELS),
        fake_response(200, LISTS),
    ]
    cards = client.get_backlog(ignore_lists=["members"])
    assert [c.name for c in cards] == ["Build Trello client", "Set up repo"]
    first = cards[0]
    assert first.list_name == "In Progress"
    assert first.owners == ["Clark Lloyd Quiming"]
    assert first.labels == ["Sprint 2"]
    assert first.due == datetime(2026, 12, 17, 10, 0, tzinfo=timezone.utc)
    assert cards[1].owners == []


@patch("app.trello_client.requests.get")
def test_get_card_moves(mock_get, client):
    mock_get.return_value = fake_response(200, [
        {
            "date": "2026-12-17T07:30:00.000Z",
            "memberCreator": {"fullName": "Deana Lara M. Ison"},
            "data": {
                "card": {"name": "Write Jenkinsfile"},
                "listBefore": {"name": "Testing / Review"},
                "listAfter": {"name": "Done"},
            },
        },
        {
            "date": "2026-12-17T07:00:00.000Z",
            "memberCreator": {"fullName": "Caessey Caparal"},
            "data": {"card": {"name": "New card"}, "list": {"name": "Product Backlog"}},
        },
    ])
    moves = client.get_card_moves(datetime(2026, 12, 17, tzinfo=timezone.utc))
    assert moves[0]["from"] == "Testing / Review"
    assert moves[0]["to"] == "Done"
    assert moves[0]["by"] == "Deana Lara M. Ison"
    assert moves[1]["from"] is None
    assert moves[1]["to"] == "Product Backlog"
    assert mock_get.call_args[1]["params"]["filter"] == "updateCard:idList,createCard"


@pytest.mark.parametrize("status, word", [
    (400, "API key"),
    (401, "Unauthorized"),
    (404, "Not found"),
    (429, "rate limit"),
    (503, "Unexpected"),
])
@patch("app.trello_client.requests.get")
def test_http_errors_are_clear(mock_get, client, status, word):
    mock_get.return_value = fake_response(status)
    with pytest.raises(TrelloError, match=word):
        client.get_lists()


@patch("app.trello_client.requests.get")
def test_error_includes_trello_reason(mock_get, client):
    response = fake_response(400)
    response.text = "invalid key"
    mock_get.return_value = response
    with pytest.raises(TrelloError, match="Trello said: invalid key"):
        client.get_members()


@patch("app.trello_client.requests.get")
def test_network_failure(mock_get, client):
    mock_get.side_effect = requests.exceptions.Timeout("slow")
    with pytest.raises(TrelloError, match="Could not reach Trello"):
        client.get_members()


def test_parse_time():
    assert parse_time(None) is None
    assert parse_time("2026-12-17T00:00:00.000Z").tzinfo is not None
