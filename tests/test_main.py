"""Unit tests for app.main. Trello and Webex are replaced with mocks."""

from datetime import datetime, timezone
from unittest.mock import patch

import pytest

from app import main
from app.config import ConfigError
from app.trello_client import Card, TrelloError

NOW = datetime(2026, 12, 17, 0, 45, tzinfo=timezone.utc)
SETTINGS = {"api_key": "k", "token": "t", "board_id": "b", "ignore_lists": ["Members"]}
CARDS = [
    Card("Build Trello client", "In Progress", owners=["Deana"], labels=["Sprint 2"]),
    Card("Set up repo", "Done", owners=["Caessey"]),
]
MOVES = [{"card": "Set up repo", "from": "In Progress", "to": "Done", "by": "Caessey",
          "when": NOW}]


@pytest.fixture
def trello():
    with patch("app.main.load_trello_settings", return_value=SETTINGS), \
         patch("app.main.TrelloClient") as client_cls:
        client = client_cls.return_value
        client.get_backlog.return_value = CARDS
        client.get_card_moves.return_value = MOVES
        yield client


def test_parser_requires_a_command():
    with pytest.raises(SystemExit):
        main.build_parser().parse_args([])


def test_parser_reads_hours_and_dry_run():
    args = main.build_parser().parse_args(["--dry-run", "updates", "--hours", "6"])
    assert args.dry_run and args.command == "updates" and args.hours == 6


def test_format_backlog_groups_by_list():
    text = main.format_backlog(CARDS)
    assert "IN PROGRESS (1)" in text and "DONE (1)" in text
    assert "Build Trello client" in text


def test_format_backlog_empty():
    assert main.format_backlog([]) == "The board has no open cards."


def test_backlog_command_prints_without_webex(trello, capsys):
    with patch("app.main.WebexClient") as webex:
        assert main.main(["backlog"]) == 0
    assert "IN PROGRESS (1)" in capsys.readouterr().out
    webex.assert_not_called()


@patch("app.main.load_webex_settings", return_value={"token": "w", "room_id": "r"})
@patch("app.main.WebexClient")
def test_standup_posts_to_webex(webex, _settings, trello):
    assert main.main(["standup"]) == 0
    posted = webex.return_value.post_message.call_args[0][0]
    assert "Daily Stand-up Reminder" in posted
    trello.get_backlog.assert_called_once_with(["Members"])


@patch("app.main.WebexClient")
def test_dry_run_does_not_post(webex, trello, capsys):
    assert main.main(["--dry-run", "updates"]) == 0
    assert "dry run" in capsys.readouterr().out
    webex.assert_not_called()


def test_updates_uses_hours_window(trello):
    args = main.build_parser().parse_args(["--dry-run", "updates", "--hours", "6"])
    main.run(args, now=NOW)
    since = trello.get_card_moves.call_args[0][0]
    assert (NOW - since).total_seconds() == 6 * 3600


def test_minutes_file_is_written(trello, tmp_path, monkeypatch):
    monkeypatch.setattr(main, "MINUTES_DIR", tmp_path)
    args = main.build_parser().parse_args(["--dry-run", "minutes"])
    main.run(args, now=NOW)
    saved = tmp_path / "standup-2026-12-17.md"
    assert saved.exists()
    assert "Stand-up Minutes" in saved.read_text(encoding="utf-8")


def test_missing_settings_exit_code_1(capsys):
    with patch("app.main.load_trello_settings", side_effect=ConfigError("Missing TRELLO_TOKEN")):
        assert main.main(["backlog"]) == 1
    assert "Setup error" in capsys.readouterr().err


def test_api_error_exit_code_2(trello, capsys):
    trello.get_backlog.side_effect = TrelloError("Trello returned HTTP 401.")
    assert main.main(["backlog"]) == 2
    assert "API error" in capsys.readouterr().err


def test_drop_ignored_removes_members_list_moves():
    moves = [
        {"card": "Deana", "from": None, "to": "Members", "by": "D", "when": NOW},
        {"card": "Task", "from": "In Progress", "to": "Done", "by": "D", "when": NOW},
    ]
    assert [m["card"] for m in main.drop_ignored(moves, ["Members"])] == ["Task"]
