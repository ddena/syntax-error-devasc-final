"""Command-line entry point for the Agile Team Backlog and Communication Bot.

Examples:
    python -m app.main backlog                 print the backlog in the terminal
    python -m app.main standup                 post the daily stand-up reminder
    python -m app.main updates --hours 24      post card moves from the last 24 hours
    python -m app.main minutes                 save stand-up minutes and post a summary
Add --dry-run to any command to print the message without posting it.
"""

import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app import standup
from app.config import ConfigError, load_trello_settings, load_webex_settings
from app.trello_client import TrelloClient, TrelloError
from app.webex_client import WebexClient, WebexError

MINUTES_DIR = Path("reports") / "minutes"


def build_parser():
    parser = argparse.ArgumentParser(
        prog="backlog-bot",
        description="Read the Trello backlog and post stand-up updates to Webex.",
    )
    parser.add_argument("--dry-run", action="store_true",
                        help="print messages instead of posting them to Webex")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("backlog", help="print the backlog grouped by list")
    standup_cmd = sub.add_parser("standup", help="post the daily stand-up reminder")
    standup_cmd.add_argument("--label", help="measure progress for one sprint label only")
    for name, text in (("updates", "post recent card moves"),
                       ("minutes", "save stand-up minutes and post a summary")):
        cmd = sub.add_parser(name, help=text)
        cmd.add_argument("--hours", type=int, default=24, help="look back this many hours")
    return parser


def format_backlog(cards):
    """Return the backlog as a plain-text table grouped by list."""
    if not cards:
        return "The board has no open cards."
    lines = []
    for list_name in dict.fromkeys(c.list_name for c in cards):
        group = [c for c in cards if c.list_name == list_name]
        lines.append(f"\n{list_name.upper()} ({len(group)})")
        lines.append(f"  {'Card':<42} {'Owner':<22} {'Due':<16} Labels")
        for card in group:
            due = standup.local(card.due) if card.due else "-"
            owners = ", ".join(card.owners) or "-"
            labels = ", ".join(card.labels) or "-"
            lines.append(f"  {card.name[:42]:<42} {owners[:22]:<22} {due:<16} {labels}")
    return "\n".join(lines)


def drop_ignored(moves, ignore_lists):
    """Remove moves into or out of lists that are not part of the workflow."""
    ignore = {name.lower() for name in ignore_lists}
    return [m for m in moves
            if (m["to"] or "").lower() not in ignore and (m["from"] or "").lower() not in ignore]


def deliver(message, dry_run):
    """Post to Webex, or print only when dry_run is set."""
    print(message)
    if dry_run:
        print("\n(dry run: nothing was posted to Webex)")
        return
    webex = load_webex_settings()
    WebexClient(webex["token"], webex["room_id"]).post_message(message)
    print("\nPosted to Webex.")


def run(args, now=None):
    now = now or datetime.now(timezone.utc)
    settings = load_trello_settings()
    trello = TrelloClient(settings["api_key"], settings["token"], settings["board_id"])

    if args.command == "backlog":
        print(format_backlog(trello.get_backlog(settings["ignore_lists"])))
        return

    if args.command == "standup":
        cards = trello.get_backlog(settings["ignore_lists"])
        deliver(standup.build_standup_message(cards, now, label=args.label), args.dry_run)
        return

    moves = drop_ignored(trello.get_card_moves(now - timedelta(hours=args.hours)),
                         settings["ignore_lists"])
    if args.command == "updates":
        deliver(standup.build_updates_message(moves, args.hours), args.dry_run)
        return

    # minutes
    cards = trello.get_backlog(settings["ignore_lists"])
    text = standup.build_minutes(cards, moves, now, args.hours)
    MINUTES_DIR.mkdir(parents=True, exist_ok=True)
    path = MINUTES_DIR / f"standup-{now.astimezone(standup.MANILA):%Y-%m-%d}.md"
    path.write_text(text, encoding="utf-8")
    print(f"Minutes saved to {path}")
    done, total, percent = standup.sprint_progress(cards)
    summary = (
        f"**Stand-up minutes saved** by the Recorder's bot.\n\n"
        f"- Board: {done} of {total} cards done ({percent}%)\n"
        f"- Card updates in the last {args.hours} hours: {len(moves)}\n"
        f"- File: `{path.as_posix()}`"
    )
    deliver(summary, args.dry_run)


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        run(args)
    except ConfigError as exc:
        print(f"Setup error: {exc}", file=sys.stderr)
        return 1
    except (TrelloError, WebexError) as exc:
        print(f"API error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
