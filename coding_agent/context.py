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

import hashlib
import subprocess
from datetime import datetime
from pathlib import Path

from .todos import todos_prompt

LABELS = {"M": "modified", "D": "deleted", "A": "added", "??": "new"}


def git(command):
    result = subprocess.run(
        f"git {command}", shell=True, capture_output=True, text=True
    )
    return result.stdout


def file_hash(path):
    """None for a missing file, rather than raising the way stage 7 did."""
    file = Path(path)
    return hashlib.md5(file.read_bytes()).hexdigest() if file.is_file() else None


def git_state():
    """path -> (status, content hash) for every file git sees as changed."""
    state = {}
    for line in git("status --porcelain").splitlines():
        path = line[3:]
        state[path] = (line[:2].strip(), file_hash(path))
    return state


LAST_STATE = git_state()


def file_changes():
    """What git sees as different since the previous turn.

    The hash is what catches edit-then-edit-again: the status code stays "M"
    across both turns, so a status-only diff would report nothing the second
    time.
    """
    global LAST_STATE
    now = git_state()
    changed = {p: state for p, state in now.items() if LAST_STATE.get(p) != state}
    LAST_STATE = now
    return changed


def changes_note():
    """Tell the model once, on the turn the change happens."""
    changed = file_changes()
    if not changed:
        return ""
    lines = [
        f"{LABELS.get(code, code)}: {path}"
        for path, (code, _) in changed.items()
    ]
    return (
        "\n<system-reminder>\n"
        "These files changed since your last turn. Read them again before "
        "editing:\n" + "\n".join(lines) + "\n</system-reminder>"
    )


def todos_note():
    """The plan, always the current one - there is only ever a single copy."""
    plan = todos_prompt()
    return f"\n<todos>\n{plan}\n</todos>" if plan else ""


def reminder():
    """The block we append to the messages on every turn."""
    return {
        "role": "user",
        "content": (
            "<env>\n"
            f"time: {datetime.now():%Y-%m-%d %H:%M}\n"
            f"git branch: {git('branch --show-current').strip() or '(detached)'}\n"
            "</env>" + todos_note() + changes_note()
        ),
    }
