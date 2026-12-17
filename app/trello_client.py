"""Read the team's backlog from the Trello REST API over HTTPS."""

from dataclasses import dataclass, field
from datetime import datetime

import requests

TRELLO_API = "https://api.trello.com/1"
TIMEOUT_SECONDS = 15

ERROR_HINTS = {
    400: "Bad request. Check the API key and the board ID.",
    401: "Unauthorized. The Trello API key or token is wrong or expired.",
    404: "Not found. The board does not exist or the token cannot see it.",
    429: "Too many requests. Trello rate limit reached, try again later.",
}


class TrelloError(Exception):
    """Raised when a Trello API call fails."""


@dataclass
class Card:
    """One backlog item from the board."""

    name: str
    list_name: str
    owners: list = field(default_factory=list)
    labels: list = field(default_factory=list)
    due: datetime = None
    due_complete: bool = False
    last_activity: datetime = None
    url: str = ""


def parse_time(value):
    """Convert a Trello ISO 8601 timestamp to an aware datetime, or None."""
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


class TrelloClient:
    """Small read-only client for one Trello board."""

    def __init__(self, api_key, token, board_id):
        if not api_key or not token or not board_id:
            raise TrelloError("Trello API key, token, and board ID are all required.")
        self.board_id = board_id
        # The key and token go in the Authorization header, not the URL,
        # so they never appear in logs or browser history.
        self.headers = {
            "Authorization": f'OAuth oauth_consumer_key="{api_key}", oauth_token="{token}"',
            "Accept": "application/json",
        }

    def _get(self, path, params=None):
        try:
            response = requests.get(
                f"{TRELLO_API}{path}",
                headers=self.headers,
                params=params or {},
                timeout=TIMEOUT_SECONDS,
            )
        except requests.exceptions.RequestException as exc:
            raise TrelloError(f"Could not reach Trello: {exc}") from exc

        if response.status_code != 200:
            hint = ERROR_HINTS.get(response.status_code, "Unexpected error from Trello.")
            reason = response.text.strip()[:80] if isinstance(response.text, str) else ""
            detail = f" Trello said: {reason}" if reason else ""
            raise TrelloError(f"Trello returned HTTP {response.status_code}. {hint}{detail}")
        return response.json()

    def get_lists(self):
        """Return the open lists of the board, each with its open cards."""
        return self._get(
            f"/boards/{self.board_id}/lists",
            {
                "cards": "open",
                "card_fields": "name,idMembers,idLabels,due,dueComplete,dateLastActivity,shortUrl",
                "fields": "name",
            },
        )

    def get_members(self):
        """Return a dictionary of member ID to full name."""
        members = self._get(f"/boards/{self.board_id}/members", {"fields": "fullName"})
        return {m["id"]: m["fullName"] for m in members}

    def get_labels(self):
        """Return a dictionary of label ID to label name."""
        labels = self._get(f"/boards/{self.board_id}/labels", {"fields": "name,color"})
        return {lb["id"]: lb["name"] or lb["color"] for lb in labels}

    def get_card_moves(self, since):
        """Return cards moved between lists or created since the given datetime."""
        actions = self._get(
            f"/boards/{self.board_id}/actions",
            {
                "filter": "updateCard:idList,createCard",
                "since": since.isoformat(),
                "limit": 100,
            },
        )
        moves = []
        for action in actions:
            data = action.get("data", {})
            moves.append({
                "card": data.get("card", {}).get("name", "(unnamed card)"),
                "from": data.get("listBefore", {}).get("name"),
                "to": (data.get("listAfter") or data.get("list") or {}).get("name"),
                "by": action.get("memberCreator", {}).get("fullName", "someone"),
                "when": parse_time(action.get("date")),
            })
        return moves

    def get_backlog(self, ignore_lists=None):
        """Return every open card on the board as a list of Card objects."""
        ignore = {name.lower() for name in (ignore_lists or [])}
        members = self.get_members()
        labels = self.get_labels()
        cards = []
        for board_list in self.get_lists():
            if board_list["name"].lower() in ignore:
                continue
            for raw in board_list.get("cards", []):
                cards.append(Card(
                    name=raw["name"],
                    list_name=board_list["name"],
                    owners=[members.get(m, "unknown") for m in raw.get("idMembers", [])],
                    labels=[labels[lb] for lb in raw.get("idLabels", []) if lb in labels],
                    due=parse_time(raw.get("due")),
                    due_complete=bool(raw.get("dueComplete")),
                    last_activity=parse_time(raw.get("dateLastActivity")),
                    url=raw.get("shortUrl", ""),
                ))
        return cards
