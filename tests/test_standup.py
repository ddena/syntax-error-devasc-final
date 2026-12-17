"""Unit tests for app.standup. Fixed cards and a fixed clock, no API calls."""

from datetime import datetime, timedelta, timezone

import pytest

from app import standup
from app.trello_client import Card

NOW = datetime(2026, 12, 17, 0, 45, tzinfo=timezone.utc)  # Dec 17, 8:45 AM PHT


@pytest.fixture
def cards():
    return [
        Card("Build Trello client", "In Progress", owners=["Deana"], labels=["Sprint 2"],
             due=NOW + timedelta(hours=5), last_activity=NOW - timedelta(hours=1)),
        Card("Write stand-up messages", "Testing / Review", owners=["Clark"],
             labels=["Sprint 2"], due=NOW - timedelta(hours=2),
             last_activity=NOW - timedelta(hours=30)),
        Card("Write README", "In Progress", owners=[], labels=["Sprint 3"]),
        Card("Set up repo", "Done", owners=["Deana"], labels=["Sprint 1"],
             due=NOW - timedelta(days=1)),
        Card("Formal documentation", "Product Backlog", labels=["Sprint 3"]),
    ]


def test_sprint_progress_all(cards):
    assert standup.sprint_progress(cards) == (1, 5, 20)


def test_sprint_progress_by_label(cards):
    assert standup.sprint_progress(cards, "Sprint 2") == (0, 2, 0)


def test_sprint_progress_empty():
    assert standup.sprint_progress([]) == (0, 0, 0)


def test_progress_bar():
    assert standup.progress_bar(60) == "[######----]"


def test_overdue_ignores_done_cards(cards):
    assert [c.name for c in standup.overdue_cards(cards, NOW)] == ["Write stand-up messages"]


def test_due_soon(cards):
    assert [c.name for c in standup.due_soon_cards(cards, NOW)] == ["Build Trello client"]


def test_stale_cards(cards):
    assert [c.name for c in standup.stale_cards(cards, NOW)] == ["Write stand-up messages"]


def test_unassigned_active(cards):
    assert [c.name for c in standup.unassigned_active(cards)] == ["Write README"]


def test_workload_groups_active_cards_by_owner(cards):
    load = standup.workload(cards)
    assert list(load) == ["Clark", "Deana"]
    assert [c.name for c in load["Deana"]] == ["Build Trello client"]


def test_standup_message_sections(cards):
    msg = standup.build_standup_message(cards, NOW)
    assert "Daily Stand-up Reminder" in msg
    assert "Thursday, December 17" in msg
    assert "1 of 5 cards done (20%)" in msg
    assert "- Deana: Build Trello client (In Progress)" in msg
    assert "OVERDUE: Write stand-up messages" in msg
    assert "Due soon: Build Trello client" in msg
    assert "No owner: Write README" in msg


def test_standup_message_when_board_is_clean():
    clean = [Card("Set up repo", "Done", owners=["Deana"])]
    msg = standup.build_standup_message(clean, NOW)
    assert "No cards are in progress yet" in msg
    assert "Nothing flagged" in msg


def test_local_time_is_philippine_time():
    assert standup.local(NOW) == "Dec 17, 8:45 AM"


def test_updates_message_lists_moves_in_order():
    moves = [
        {"card": "B", "from": "In Progress", "to": "Done", "by": "Clark",
         "when": NOW - timedelta(hours=1)},
        {"card": "A", "from": None, "to": "Product Backlog", "by": "Caessey",
         "when": NOW - timedelta(hours=3)},
    ]
    msg = standup.build_updates_message(moves, 24)
    lines = msg.splitlines()
    assert lines[2].startswith("- Caessey added **A** to Product Backlog")
    assert lines[3].startswith("- Clark moved **B** from In Progress to Done")
    assert "2 update(s), 1 card(s) moved to Done." in msg


def test_updates_message_when_nothing_moved():
    assert "No cards were created or moved." in standup.build_updates_message([], 24)


def test_minutes_document(cards):
    text = standup.build_minutes(cards, [], NOW, 24)
    assert text.startswith("# Stand-up Minutes: Team Syntax Error")
    assert "- In Progress: 2" in text
    assert "- Overall: 1 of 5 cards done (20%)" in text
    assert "No cards were created or moved." in text
    assert "## Blockers raised" in text


def test_updates_message_shows_only_latest_moves():
    moves = [{"card": f"Card {i}", "from": "In Progress", "to": "Done", "by": "Deana",
              "when": NOW - timedelta(minutes=60 - i)} for i in range(15)]
    msg = standup.build_updates_message(moves, 24, limit=10)
    assert "...and 5 earlier update(s) not shown" in msg
    assert "Card 4**" not in msg and "Card 14**" in msg
    assert "15 update(s), 15 card(s) moved to Done." in msg
