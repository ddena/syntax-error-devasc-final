# Agile Team Backlog and Communication Bot

**Team Syntax Error | IT26210 System Integration and Architecture (DEVASC) | University of Santo Tomas**

A Python bot that reads the team's Trello board through the Trello REST API and keeps the Scrum team
informed in Webex. It posts a daily stand-up reminder, a digest of task updates, and stand-up minutes
for the Recorder. Every commit to `main` is linted, unit tested, and reported to Webex by a Jenkins
CI pipeline.

## What the bot posts

| Command | Message in Webex |
|---|---|
| `standup` | Daily stand-up reminder: sprint progress bar, each member's active cards, the three stand-up questions, and a "Needs attention" list (overdue, due within 24 hours, no activity in 24 hours, no owner) |
| `updates --hours N` | Task updates: who created or moved which card, from which list to which list, in time order (latest 10 shown) |
| `minutes` | Saves dated stand-up minutes as Markdown in `reports/minutes/` and posts a short summary |
| `backlog` | Prints the backlog as a table in the terminal (no Webex post) |

Add `--dry-run` before any command to print the message without posting it.

## Architecture

```
GitHub (main) --poll every minute--> Jenkins CI job: install, flake8, pytest --> Webex build notice
Jenkins stand-up job (weekdays 8:45 AM PHT) --> app.main standup / updates
app.main --HTTPS GET--> Trello REST API (lists, cards, members, labels, actions)
app.main --HTTPS POST--> Webex Messages API (bot token) --> Team Webex space
```

| Module | Purpose |
|---|---|
| `app/config.py` | Loads settings from `.env` or Jenkins credentials and strips stray whitespace |
| `app/trello_client.py` | Read-only Trello client; key and token are sent in the `Authorization` header, never in the URL |
| `app/standup.py` | Pure functions that turn cards and card moves into Markdown messages |
| `app/webex_client.py` | Posts Markdown messages to one Webex space with clear errors for 401, 403, 404, and 429 |
| `app/notify.py` | Posts the Jenkins build result (status, commit, author, build link) to Webex |
| `app/main.py` | Command-line interface |
| `Jenkinsfile` | CI pipeline run on every new commit to `main` |
| `Jenkinsfile.standup` | Scheduled pipeline that posts the stand-up and task updates on weekdays |

## Setup

Requirements: Python 3.11 or newer, a Trello account, and a Webex bot.

```bash
git clone https://github.com/ddena/syntax-error-devasc-final.git
cd syntax-error-devasc-final
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Linux or macOS
pip install -r requirements.txt
copy .env.example .env         # cp on Linux or macOS
```

Fill in `.env`:

| Setting | Where to get it |
|---|---|
| `WEBEX_BOT_TOKEN` | developer.webex.com > My Webex Apps > Create a Bot |
| `WEBEX_ROOM_ID` | developer.webex.com > Rooms > List Rooms (the bot must be a member of the space) |
| `TRELLO_API_KEY` | trello.com/power-ups/admin > your app > Trello Auth |
| `TRELLO_TOKEN` | The Token link next to the API key, then Allow |
| `TRELLO_BOARD_ID` | The code after `/b/` in the board URL |
| `TRELLO_IGNORE_LISTS` | Lists that are not part of the workflow, comma separated (default `Members`) |

`.env` is listed in `.gitignore` and must never be committed.

## Usage

```bash
python -m app.main backlog
python -m app.main --dry-run standup
python -m app.main standup
python -m app.main updates --hours 24
python -m app.main minutes
```

Exit codes: `0` success, `1` missing setting, `2` Trello or Webex API error.

## Testing

```bash
python -m pytest -v
python -m flake8
```

All Trello and Webex calls are replaced with `unittest.mock`, so the tests need no tokens or network.

## CI/CD with Jenkins

Jenkins runs in Docker on the DEVASC virtual machine.

- **`syntax-error-ci`** uses `Jenkinsfile`. It polls GitHub every minute because GitHub cannot reach
  the local VM with a webhook. Stages: Install, Lint (flake8), Unit Tests (pytest with a JUnit report).
  The result is posted to Webex with the commit and author.
- **`syntax-error-standup`** uses `Jenkinsfile.standup` and runs on weekdays at 8:45 AM Philippine
  time, 15 minutes before the team's stand-up.

Jenkins credentials (Secret text): `webex-bot-token`, `webex-room-id`, `trello-api-key`,
`trello-token`, `trello-board-id`.

## Team and workflow

| Member | Scrum role | Technical role |
|---|---|---|
| Caessey G. Caparal | Scrum Leader | Sprint planning, pull request review and merging |
| Deana Lara M. Ison | Developer | Lead Developer and QA |
| Clark Lloyd O. Quiming | Developer | Developer and QA |
| Rose Mae A. Triste | Recorder | Meeting minutes, documentation, video |

Each feature is built on its own branch (`feature/...` or `fix/...`), tested locally with pytest and
flake8, and merged into `main` only through a pull request reviewed by the Scrum Leader. The product
backlog is the same Trello board the bot reads.

## Limitations

- Read-only: the bot does not create or move Trello cards.
- One-way: it posts to Webex but does not answer commands typed in the space, which would need a
  public webhook endpoint.
- Secrets live in `.env` and Jenkins Credentials, suitable for a lab but not for production.
- Jenkins runs on a local VM, so CI and the scheduled stand-up run only while the VM is on.

Demo commit for the video.

Demo commit for the video.

Demo commit for the video.

Demo commit for the video.
