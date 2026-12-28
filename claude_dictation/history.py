"""The dictation log: what Whisper heard, what Claude made of it, and what you sent."""
from __future__ import annotations

import json
import os
from typing import TypedDict

from .config import HISTORY, HISTORY_FILE, STATE_DIR, log, private_dir

TAIL = 1024 * 1024  # bytes read back for "paste again", so a long history costs nothing


class Row(TypedDict):
    """One dictation in the log. None: it did not get that far."""
    ts: str
    project: str
    mode: str
    tech: bool
    audio_s: float
    stt_s: float
    cleanup_s: float | None
    whisper: str
    claude: str | None
    raw: str
    cleaned: str | None
    final: str | None
    warning: str | None
    delivery: str | None
    error: str | None


def append(entry: Row) -> bool:
    """Adds one dictation, and says whether it did. Only you can read the file."""
    if not HISTORY:
        return False
    try:
        private_dir(STATE_DIR)
        fd = os.open(HISTORY_FILE, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        with open(fd, "a", encoding="utf-8") as f:
            os.fchmod(fd, 0o600)  # one written before this was readable by others
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError as e:  # a full disk must not make a dictation that was pasted look failed
        log(f"the history was not written: {e}")
        return False
    return True


def last_text() -> str | None:
    """The text you last accepted, for "paste again". Never one you discarded."""
    try:
        with HISTORY_FILE.open("rb") as f:
            size = f.seek(0, os.SEEK_END)
            f.seek(max(0, size - TAIL))
            lines = f.read().splitlines()
    except OSError:
        return None
    for line in reversed(lines):
        try:
            text = json.loads(line).get("final")
        except (ValueError, AttributeError):
            continue
        if text:
            return text
    return None
