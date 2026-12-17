"""Unit tests for app.config."""

import pytest

from app import config


def test_value_is_stripped(monkeypatch):
    monkeypatch.setenv("WEBEX_BOT_TOKEN", "  abc123 \n")
    assert config.get_setting("WEBEX_BOT_TOKEN") == "abc123"


def test_missing_required_value_raises(monkeypatch):
    monkeypatch.delenv("SOME_MISSING_SETTING", raising=False)
    with pytest.raises(config.ConfigError, match="SOME_MISSING_SETTING"):
        config.get_setting("SOME_MISSING_SETTING")


def test_blank_required_value_raises(monkeypatch):
    monkeypatch.setenv("WEBEX_ROOM_ID", "   ")
    with pytest.raises(config.ConfigError):
        config.get_setting("WEBEX_ROOM_ID")


def test_optional_value_uses_default(monkeypatch):
    monkeypatch.delenv("OPTIONAL_SETTING", raising=False)
    assert config.get_setting("OPTIONAL_SETTING", required=False, default="x") == "x"


def test_load_webex_settings(monkeypatch):
    monkeypatch.setenv("WEBEX_BOT_TOKEN", "tok")
    monkeypatch.setenv("WEBEX_ROOM_ID", "room")
    assert config.load_webex_settings() == {"token": "tok", "room_id": "room"}


def test_load_trello_settings(monkeypatch):
    monkeypatch.setenv("TRELLO_API_KEY", " key ")
    monkeypatch.setenv("TRELLO_TOKEN", "tok")
    monkeypatch.setenv("TRELLO_BOARD_ID", "kNyz4eqM")
    monkeypatch.setenv("TRELLO_IGNORE_LISTS", "Members, Archive")
    settings = config.load_trello_settings()
    assert settings["api_key"] == "key"
    assert settings["ignore_lists"] == ["Members", "Archive"]
