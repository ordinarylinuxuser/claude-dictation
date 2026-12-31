"""`dictate key`: asks for the Anthropic API key unseen, asks Anthropic about it, and saves it for dictation only."""
from __future__ import annotations

import getpass
import subprocess
import sys
import warnings
from urllib.parse import urlsplit

from . import ipc
from .claude import KEY_FILE, KEY_SHAPE, KEY_TROUBLE, check_key, current_key
from .config import API_URL, REPO_DIR, in_settings_file
from .project import write_in

RESTART = "Run: systemctl --user restart dictate"


class CannotAsk(Exception):
    """There is no place to type the key unseen. The message is for the user."""


class Terminal:
    """Asks and answers in the terminal."""

    def ask(self, text: str) -> str | None:
        print(text)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)  # it would show the key
                return getpass.getpass("Key (it stays hidden): ")
        except getpass.GetPassWarning:
            raise CannotAsk("There is no terminal here that can hide the key. Run: dictate key --gui") from None
        except (EOFError, KeyboardInterrupt):
            return None

    def sure(self, text: str) -> bool:
        try:
            return input(f"{text} [y/N] ").strip().lower() in ("y", "yes")
        except (EOFError, KeyboardInterrupt):
            return False

    def say(self, text: str, bad: bool = False) -> None:
        print(text, file=sys.stderr if bad else sys.stdout)


class Dialogs:
    """Asks and answers in windows of their own, for the tray."""

    def _show(self, kind: str, text: str) -> tuple[bool, str]:
        try:
            r = subprocess.run(["kdialog", "--title", "Claude Dictation", kind, text], capture_output=True, text=True)
        except OSError:
            raise CannotAsk("kdialog isn't installed. Run in a terminal: dictate key") from None
        if r.returncode not in (0, 1):  # 1 is Cancel, or No
            raise CannotAsk("The dialog could not open. Run in a terminal: dictate key")
        return r.returncode == 0, r.stdout

    def ask(self, text: str) -> str | None:
        ok, key = self._show("--password", text)
        return key if ok else None

    def sure(self, text: str) -> bool:
        return self._show("--warningyesno", text)[0]

    def say(self, text: str, bad: bool = False) -> None:
        self._show("--error" if bad else "--msgbox", text)


def run(gui: bool) -> int:
    """Asks for a new key and saves it. gui: in dialogs, not in the terminal. No failure ever shows the key."""
    talk = Dialogs() if gui else Terminal()
    try:
        return _set_key(talk)
    except CannotAsk as e:
        text = str(e)
    except Exception as e:  # its text or its traceback could hold the key
        text = f"The key was not saved: {getattr(e, 'strerror', None) or type(e).__name__}."
    print(text, file=sys.stderr)
    if gui:
        ipc.notice("key", text)
    return 1


def _set_key(talk: Terminal | Dialogs) -> int:
    try:
        import anthropic  # noqa: F401  (before anyone types a key that could not be checked)
    except ImportError:
        talk.say(f"The Python environment is not complete. Run: {REPO_DIR / 'install.sh'}", bad=True)
        return 1
    if in_settings_file("ANTHROPIC_API_KEY"):
        talk.say("Your key is set in ~/.config/dictate/env, and that one counts. Change it there, or delete the line "
                 f"DICTATE_ANTHROPIC_API_KEY and run this again. Then restart the service. {RESTART}", bad=True)
        return 1
    text = (f"Paste your Anthropic API key. It is checked with {urlsplit(API_URL).hostname}, "
            "and used for dictation only.")
    while True:
        key = (talk.ask(text) or "").strip()
        if not key:
            if isinstance(talk, Terminal):  # a closed dialog says it already
                talk.say("Nothing was changed.")
            return 1
        if not KEY_SHAPE.fullmatch(key):
            text = ("That doesn't look like a key: it has a space, a line break or an unusual character in it. "
                    "Paste it again.")
            continue
        problem = check_key(key)
        if problem != KEY_TROUBLE["refused"]:
            break
        text = f"{problem}, so it was not saved. Paste another one."
    if problem:
        replaces = "" if current_key().problem == "missing" else " It replaces the key you have."
        if not talk.sure(f"The key could not be checked: {problem}. Save it anyway?{replaces}"):
            talk.say("Nothing was changed.")
            return 1
    path = KEY_FILE.resolve()  # it may be a link, to your dotfiles for one
    write_in(path.parent, path.name, key + "\n", mode=0o600)
    done = ("The key is saved, but was not checked. To check it later, run: dictate doctor" if problem else
            "Anthropic accepts the key. It is saved, and counts from the next dictation. "
            "If you copied it, it may still be in your clipboard history.")
    status = ipc.status()
    if status and status.get("key"):  # it has one of its own, from settings that are gone now
        done += f" The service still uses an older key. {RESTART}"
    talk.say(done)
    return 0
