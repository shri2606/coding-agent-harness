"""Late injection: a small block appended just before we send.

It goes at the END of the message list so the stable prefix in front of it
stays cached. Anything volatile belongs here; anything fixed belongs in the
system prompt. Putting a clock in the prefix invalidates the cache on every
turn and the whole transcript is recomputed at full price.

The block is never stored in `messages` - it is built fresh per request, so it
cannot go stale and cannot accumulate.
"""

import subprocess
from datetime import datetime


def git_branch():
    """The current branch name, or "(detached)" if there isn't one."""
    result = subprocess.run(
        "git branch --show-current", shell=True, capture_output=True, text=True
    )
    return result.stdout.strip() or "(detached)"


def reminder():
    """The block we append to the messages on every turn."""
    return {
        "role": "user",
        "content": (
            "<env>\n"
            f"time: {datetime.now():%Y-%m-%d %H:%M}\n"
            f"git branch: {git_branch()}\n"
            "</env>"
        ),
    }
