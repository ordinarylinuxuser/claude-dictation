"""The dictation log: what Whisper heard, what Claude made of it, and what you sent."""
from __future__ import annotations

import contextlib
import json
import os
import shutil
import threading
import time
from datetime import datetime
from typing import TypedDict

from .config import HISTORY, HISTORY_DAYS, HISTORY_FILE, STATE_DIR, log, private_dir

TAIL = 1024 * 1024  # bytes read back for "paste again", so a long history costs nothing
_WRITING = threading.Lock()  # only the service writes, from two threads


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
        with _WRITING:
            fd = os.open(HISTORY_FILE, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
            with open(fd, "a", encoding="utf-8") as f:
                os.fchmod(fd, 0o600)  # one written before this was readable by others
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError as e:  # a full disk must not make a dictation that was pasted look failed
        log(f"the history was not written: {e}")
        return False
    return True


def _said_at(line: bytes) -> float | None:
    """When a line was dictated, or None if it doesn't say."""
    try:
        return datetime.fromisoformat(json.loads(line)["ts"]).timestamp()  # with no offset, it is local time
    except (ValueError, TypeError, KeyError, OverflowError, OSError):
        return None


def forget_old() -> None:
    """Deletes the dictations older than HISTORY_DAYS. They are in order, so all before the first young one go."""
    path = HISTORY_FILE.resolve()  # it may be a link
    new = path.with_name(f".{path.name}.new")
    with contextlib.suppress(OSError):  # one that a stopped service left behind
        new.unlink()
    if not HISTORY_DAYS:
        return
    oldest = time.time() - HISTORY_DAYS * 86400
    try:
        with _WRITING, HISTORY_FILE.open("rb") as f:
            old = passed = 0  # the bytes that go, and those read
            for line in f:
                said = _said_at(line)
                if said is not None and said >= oldest:
                    break
                passed += len(line)
                if said is not None:  # a line that doesn't say when goes only with an old one after it
                    old = passed
            if not old:
                return
            f.seek(old)
            try:
                with open(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as rest:
                    shutil.copyfileobj(f, rest)
                new.replace(path)
            finally:
                new.unlink(missing_ok=True)  # still there only when something failed
        log(f"deleted the dictations older than {HISTORY_DAYS:g} days from the history")
    except FileNotFoundError:
        pass
    except OSError as e:
        log(f"the old dictations were not deleted: {e}")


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
