"""Send one test message to the Webex space to confirm the bot setup works."""

from app.config import load_webex_settings
from app.webex_client import WebexClient


def main():
    settings = load_webex_settings()
    client = WebexClient(settings["token"], settings["room_id"])
    message_id = client.post_message(
        "**Team Syntax Error bot is online.** Test message from the IT26210 final project."
    )
    print(f"Message sent. ID: {message_id}")


if __name__ == "__main__":
    main()
