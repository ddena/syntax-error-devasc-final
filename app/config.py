"""Load settings from a .env file or from environment variables (Jenkins credentials)."""

import os

from dotenv import load_dotenv


class ConfigError(Exception):
    """Raised when a required setting is missing or blank."""


def get_setting(name, required=True, default=None):
    """Return a setting with surrounding spaces and newlines removed.

    Pasted tokens often carry a trailing space or newline, which makes the API
    reject them with HTTP 401, so every value is stripped before use.
    """
    load_dotenv()
    value = os.getenv(name, default)
    if value is not None:
        value = value.strip()
    if required and not value:
        raise ConfigError(f"Missing required setting: {name}. Add it to .env or Jenkins.")
    return value


def load_webex_settings():
    """Return the Webex token and room ID as a dictionary."""
    return {
        "token": get_setting("WEBEX_BOT_TOKEN"),
        "room_id": get_setting("WEBEX_ROOM_ID"),
    }


def load_trello_settings():
    """Return the Trello API key, token, board ID, and lists to ignore."""
    ignore = get_setting("TRELLO_IGNORE_LISTS", required=False, default="Members")
    return {
        "api_key": get_setting("TRELLO_API_KEY"),
        "token": get_setting("TRELLO_TOKEN"),
        "board_id": get_setting("TRELLO_BOARD_ID"),
        "ignore_lists": [name.strip() for name in ignore.split(",") if name.strip()],
    }
