"""Transcripts on disk. One JSONL file per chat.

The file is an append-only log of events, not a snapshot of state. `save` only
ever writes the lines that aren't on disk yet, tracked by the WRITTEN cursor,
because the agent loop calls it several times per iteration and rewriting a
whole transcript that often is slow and loses everything if we die mid-write.

A rewind is itself an entry. Replaying the log applies it, so going back in the
conversation never destroys the branch you left - it is still in the file.
"""

import json
from datetime import datetime
from pathlib import Path

# State follows the user, not the project: the installed command runs inside
# other people's repos and must not litter them. Flattening the cwd keeps each
# project's transcripts apart while staying inside your own home directory.
PROJECT = str(Path.cwd().resolve()).replace("/", "-")
SESSION_DIR = Path.home() / ".coding_agent" / "sessions" / PROJECT
CURRENT = datetime.now().strftime("%Y%m%d-%H%M%S")
WRITTEN = 0  # how many messages are already on disk


def path_for(session_id):
    return SESSION_DIR / f"{session_id}.jsonl"


def save(messages):
    """Append what is new. Never rewrite what is already on disk."""
    global WRITTEN
    SESSION_DIR.mkdir(parents=True, exist_ok=True)
    with path_for(CURRENT).open("a") as f:
        for message in messages[WRITTEN:]:
            f.write(json.dumps(message) + "\n")
    WRITTEN = len(messages)


def rewind_to(count):
    """Record a rewind as an entry, so the old messages stay in the file."""
    global WRITTEN
    with path_for(CURRENT).open("a") as f:
        f.write(json.dumps({"rewind_to": count}) + "\n")
    WRITTEN = count


def load(session_id):
    """Replay the log: messages accumulate, rewinds cut them back."""
    messages = []
    for line in path_for(session_id).read_text().splitlines():
        entry = json.loads(line)
        if "rewind_to" in entry:
            del messages[entry["rewind_to"]:]
        else:
            messages.append(entry)
    return messages


def open_session(session_id):
    """Switch to a past chat and become it."""
    global CURRENT, WRITTEN
    CURRENT = session_id
    messages = load(session_id)
    WRITTEN = len(messages)
    return messages


def title(messages):
    """The first thing the user said, for the session picker."""
    for message in messages:
        if message["role"] == "user":
            return " ".join(str(message.get("content") or "").split())[:60]
    return "(empty)"


def all_sessions():
    """Newest first."""
    if not SESSION_DIR.exists():
        return []
    files = sorted(
        SESSION_DIR.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True
    )
    return [{"id": p.stem, "title": title(load(p.stem))} for p in files]
