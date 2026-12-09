"""Late injection: a small block appended just before we send.

It goes at the END of the message list so the stable prefix in front of it
stays cached. Anything volatile belongs here; anything fixed belongs in the
system prompt. Putting a clock in the prefix invalidates the cache on every
turn and the whole transcript is recomputed at full price.

The block is never stored in `messages` - it is built fresh per request, so it
cannot go stale and cannot accumulate.

Freshness asks git what moved rather than tracking what the agent read. That
sees the whole working tree, compares content instead of timestamps, and
reports a deletion as data instead of raising.
"""

import subprocess
from datetime import datetime

LABELS = {"M": "modified", "D": "deleted", "A": "added", "??": "new"}


def git(command):
    result = subprocess.run(
        f"git {command}", shell=True, capture_output=True, text=True
    )
    return result.stdout


def git_status():
    """path -> status code, straight from git."""
    return {
        line[3:]: line[:2].strip()
        for line in git("status --porcelain").splitlines()
    }


LAST_STATUS = git_status()


def file_changes():
    """What git sees as different since the previous turn."""
    global LAST_STATUS
    now = git_status()
    changed = {p: c for p, c in now.items() if LAST_STATUS.get(p) != c}
    LAST_STATUS = now
    return changed


def changes_note():
    """Tell the model once, on the turn the change happens."""
    changed = file_changes()
    if not changed:
        return ""
    lines = [f"{LABELS.get(code, code)}: {path}" for path, code in changed.items()]
    return (
        "\n<system-reminder>\n"
        "These files changed since your last turn. Read them again before "
        "editing:\n" + "\n".join(lines) + "\n</system-reminder>"
    )


def reminder():
    """The block we append to the messages on every turn."""
    return {
        "role": "user",
        "content": (
            "<env>\n"
            f"time: {datetime.now():%Y-%m-%d %H:%M}\n"
            f"git branch: {git('branch --show-current').strip() or '(detached)'}\n"
            "</env>" + changes_note()
        ),
    }
