"""Unit tests for app.notify. No real Webex or git calls are made."""

import subprocess
from unittest.mock import MagicMock, patch

from app import notify
from app.webex_client import WebexError


def test_build_message_success():
    msg = notify.build_message("SUCCESS", "syntax-ci", "5", "9ec761b1234", "Deana", "http://j/5")
    assert "PASSED" in msg
    assert "`9ec761b`" in msg
    assert "by Deana" in msg
    assert "http://j/5" in msg


def test_build_message_failure():
    msg = notify.build_message("failure", "syntax-ci", "4", "abc", "Clark", "http://j/4")
    assert "FAILED" in msg
    assert "#4" in msg


def test_build_message_unknown_commit():
    msg = notify.build_message("SUCCESS", "job", "1", "", "unknown", "n/a")
    assert "`unknown`" in msg


@patch("app.notify.subprocess.run")
def test_last_commit_author(mock_run):
    mock_run.return_value = MagicMock(stdout="Deana Lara Ison\n")
    assert notify.last_commit_author() == "Deana Lara Ison"


@patch("app.notify.subprocess.run", side_effect=subprocess.CalledProcessError(1, "git"))
def test_last_commit_author_without_git(_mock_run):
    assert notify.last_commit_author() == "unknown"


@patch("app.notify.last_commit_author", return_value="Deana")
@patch("app.notify.WebexClient")
@patch("app.notify.load_webex_settings", return_value={"token": "t", "room_id": "r"})
def test_main_posts_message(_settings, mock_client, _author, monkeypatch):
    monkeypatch.setenv("JOB_NAME", "syntax-ci")
    monkeypatch.setenv("BUILD_NUMBER", "7")
    assert notify.main(["SUCCESS"]) == 0
    posted = mock_client.return_value.post_message.call_args[0][0]
    assert "PASSED" in posted and "syntax-ci" in posted


@patch("app.notify.last_commit_author", return_value="Deana")
@patch("app.notify.WebexClient")
@patch("app.notify.load_webex_settings", return_value={"token": "t", "room_id": "r"})
def test_main_never_fails_when_webex_is_down(_settings, mock_client, _author):
    mock_client.return_value.post_message.side_effect = WebexError("down")
    assert notify.main(["FAILURE"]) == 0
