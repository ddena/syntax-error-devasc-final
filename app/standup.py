"""Turn the Trello backlog into Webex messages for the Scrum Leader and Recorder.

Every function here is pure: it takes cards and a "now" time and returns text,
so it can be unit tested without Trello, Webex, or a real clock.
"""

from datetime import timedelta, timezone

MANILA = timezone(timedelta(hours=8), "PHT")
DONE_LIST = "done"
ACTIVE_LISTS = {"in progress", "testing / review"}
STALE_AFTER_HOURS = 48
DUE_SOON_HOURS = 24


def local(dt):
    """Format a datetime in Philippine time, for example 'Dec 17, 2:30 PM'."""
    return dt.astimezone(MANILA).strftime("%b %d, %I:%M %p").replace(" 0", " ")


def is_done(card):
    return card.list_name.lower() == DONE_LIST or card.due_complete


def is_active(card):
    return card.list_name.lower() in ACTIVE_LISTS


def sprint_progress(cards, label=None):
    """Return (done, total, percent) for all cards, or only cards with a sprint label."""
    scope = [c for c in cards if label is None or label in c.labels]
    done = sum(1 for c in scope if is_done(c))
    total = len(scope)
    percent = round(done * 100 / total) if total else 0
    return done, total, percent


def progress_bar(percent, width=10):
    filled = round(percent * width / 100)
    return "[" + "#" * filled + "-" * (width - filled) + "]"


def overdue_cards(cards, now):
    return [c for c in cards if c.due and c.due < now and not is_done(c)]


def due_soon_cards(cards, now, hours=DUE_SOON_HOURS):
    limit = now + timedelta(hours=hours)
    return [c for c in cards if c.due and now <= c.due <= limit and not is_done(c)]


def stale_cards(cards, now, hours=STALE_AFTER_HOURS):
    """Active cards nobody has touched for a while: a sign of a hidden blocker."""
    limit = now - timedelta(hours=hours)
    return [c for c in cards if is_active(c) and c.last_activity and c.last_activity < limit]


def unassigned_active(cards):
    return [c for c in cards if is_active(c) and not c.owners]


def workload(cards):
    """Return {member: [active cards]} so each person sees their own focus."""
    result = {}
    for card in cards:
        if not is_active(card):
            continue
        for owner in card.owners:
            result.setdefault(owner, []).append(card)
    return dict(sorted(result.items()))


def build_standup_message(cards, now, team="Team Syntax Error", label=None):
    """Return the Markdown daily stand-up reminder."""
    done, total, percent = sprint_progress(cards, label)
    scope = f" ({label})" if label else ""
    lines = [
        f"**Daily Stand-up Reminder | {team}**",
        f"{now.astimezone(MANILA).strftime('%A, %B %d')}. Stand-up starts in 15 minutes.",
        "",
        "Come ready to answer: **What did I finish? What will I do today? What is blocking me?**",
        "",
        f"**Sprint progress{scope}:** {progress_bar(percent)} {done} of {total} cards done "
        f"({percent}%)",
        "",
        "**Today's focus by member**",
    ]
    members = workload(cards)
    if members:
        for owner, owned in members.items():
            names = ", ".join(f"{c.name} ({c.list_name})" for c in owned)
            lines.append(f"- {owner}: {names}")
    else:
        lines.append("- No cards are in progress yet. Pull a card from the Sprint Backlog.")

    attention = []
    for card in overdue_cards(cards, now):
        attention.append(f"- OVERDUE: {card.name} (was due {local(card.due)})")
    for card in due_soon_cards(cards, now):
        attention.append(f"- Due soon: {card.name} (due {local(card.due)})")
    for card in stale_cards(cards, now):
        attention.append(f"- No activity in {STALE_AFTER_HOURS}h: {card.name}")
    for card in unassigned_active(cards):
        attention.append(f"- No owner: {card.name}")
    lines += ["", "**Needs attention**"] + (attention or ["- Nothing flagged. Good work."])
    return "\n".join(lines)


MAX_UPDATES_SHOWN = 10


def build_updates_message(moves, hours, limit=MAX_UPDATES_SHOWN):
    """Return the Markdown task update digest of card moves, newest last.

    Only the latest `limit` moves are listed so the Webex message stays readable.
    """
    lines = [f"**Task updates in the last {hours} hours**", ""]
    if not moves:
        lines.append("No cards were created or moved.")
        return "\n".join(lines)
    ordered = sorted(moves, key=lambda m: m["when"])
    hidden = max(0, len(ordered) - limit)
    if hidden:
        lines.append(f"- ...and {hidden} earlier update(s) not shown")
    for move in ordered[hidden:]:
        when = local(move["when"]) if move["when"] else "unknown time"
        if move["from"]:
            action = f"moved **{move['card']}** from {move['from']} to {move['to']}"
        else:
            action = f"added **{move['card']}** to {move['to']}"
        lines.append(f"- {move['by']} {action} ({when})")
    completed = sum(1 for m in moves if (m["to"] or "").lower() == DONE_LIST)
    lines += ["", f"{len(moves)} update(s), {completed} card(s) moved to Done."]
    return "\n".join(lines)


def build_minutes(cards, moves, now, hours, team="Team Syntax Error"):
    """Return stand-up minutes for the Recorder as a Markdown document."""
    done, total, percent = sprint_progress(cards)
    counts = {}
    for card in cards:
        counts[card.list_name] = counts.get(card.list_name, 0) + 1
    lines = [
        f"# Stand-up Minutes: {team}",
        f"Date: {now.astimezone(MANILA).strftime('%B %d, %Y %I:%M %p')} (PHT)",
        "",
        "## Board snapshot",
    ]
    lines += [f"- {name}: {count}" for name, count in counts.items()]
    lines += [f"- Overall: {done} of {total} cards done ({percent}%)", "", "## Owners"]
    for owner, owned in workload(cards).items():
        lines.append(f"- {owner}: " + ", ".join(c.name for c in owned))
    lines += ["", f"## Changes in the last {hours} hours"]
    lines += build_updates_message(moves, hours).splitlines()[2:]
    lines += ["", "## Blockers raised", "- (Recorder fills in during the meeting)"]
    return "\n".join(lines) + "\n"
