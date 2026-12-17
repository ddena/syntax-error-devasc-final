"""Small client for the Webex Messages REST API over HTTPS."""

import requests

WEBEX_API = "https://webexapis.com/v1"
TIMEOUT_SECONDS = 15

ERROR_HINTS = {
    400: "Bad request. Check the message text and room ID format.",
    401: "Unauthorized. The Webex token is wrong or expired.",
    403: "Forbidden. The bot is not a member of this space.",
    404: "Not found. The room ID does not exist or the bot cannot see it.",
    429: "Too many requests. Webex rate limit reached, try again later.",
}


class WebexError(Exception):
    """Raised when a Webex API call fails."""


class WebexClient:
    """Send Markdown messages to one Webex space."""

    def __init__(self, token, room_id):
        if not token or not room_id:
            raise WebexError("Webex token and room ID are both required.")
        self.room_id = room_id
        self.headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

    def post_message(self, markdown):
        """Post a Markdown message and return the new message ID."""
        if not markdown or not markdown.strip():
            raise WebexError("Message text is empty.")
        payload = {"roomId": self.room_id, "markdown": markdown}
        try:
            response = requests.post(
                f"{WEBEX_API}/messages",
                headers=self.headers,
                json=payload,
                timeout=TIMEOUT_SECONDS,
            )
        except requests.exceptions.RequestException as exc:
            raise WebexError(f"Could not reach Webex: {exc}") from exc

        if response.status_code != 200:
            hint = ERROR_HINTS.get(response.status_code, "Unexpected error from Webex.")
            raise WebexError(f"Webex returned HTTP {response.status_code}. {hint}")
        return response.json().get("id")
