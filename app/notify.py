"""Post the Jenkins build result to Webex.

Jenkins runs this in the post section of the Jenkinsfile:
    python -m app.notify SUCCESS
    python -m app.notify FAILURE
A Webex problem never fails the build: errors are printed and the script exits 0.
"""

import os
import subprocess
import sys

from app.config import ConfigError, load_webex_settings
from app.webex_client import WebexClient, WebexError

STATUS_LABELS = {
    "SUCCESS": "PASSED",
    "FAILURE": "FAILED",
    "UNSTABLE": "UNSTABLE",
    "ABORTED": "ABORTED",
}


def last_commit_author():
    """Return the author name of the latest commit, or 'unknown'."""
    try:
        result = subprocess.run(
            ["git", "log", "-1", "--format=%an"],
            capture_output=True, text=True, check=True, timeout=10,
        )
        return result.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def build_message(status, job, build_number, commit, author, build_url):
    """Return the Markdown build notice."""
    label = STATUS_LABELS.get(status.upper(), status.upper())
    short_commit = (commit or "unknown")[:7]
    return (
        f"**Jenkins build {label}** for `{job}` #{build_number}\n\n"
        f"- Commit: `{short_commit}` by {author}\n"
        f"- Build log: {build_url}"
    )


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    status = argv[0] if argv else "UNKNOWN"
    message = build_message(
        status,
        os.getenv("JOB_NAME", "local-run"),
        os.getenv("BUILD_NUMBER", "0"),
        os.getenv("GIT_COMMIT", ""),
        last_commit_author(),
        os.getenv("BUILD_URL", "n/a"),
    )
    print(message)
    try:
        settings = load_webex_settings()
        WebexClient(settings["token"], settings["room_id"]).post_message(message)
        print("Build notice posted to Webex.")
    except (ConfigError, WebexError) as exc:
        print(f"Warning: build notice not sent: {exc}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
