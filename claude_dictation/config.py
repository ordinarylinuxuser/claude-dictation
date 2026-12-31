"""Paths, DICTATE_* settings from the environment, and the settings you switch at runtime."""
from __future__ import annotations

import math
import os
import re
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict

APP = "dictate"
DESKTOP_ID = "claude-dictation"  # the installer's .desktop file; groups notifications in KDE
HOME = Path.home()
PACKAGE_DIR = Path(__file__).resolve().parent
REPO_DIR = PACKAGE_DIR.parent
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/tmp/{APP}-{os.getuid()}")
SOCK = RUNTIME / f"{APP}.sock"
CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config") / APP
STATE_DIR = Path(os.environ.get("XDG_STATE_HOME") or HOME / ".local/state") / APP
PROJECT_FILE = STATE_DIR / "current-project.json"
HISTORY_FILE = STATE_DIR / "history.jsonl"
VENV_PYTHON = HOME / ".local/share/dictate/venv/bin/python"
PROMPT_FILE = PACKAGE_DIR / "prompts" / "cleanup.md"
SCAN_PROMPT_FILE = PACKAGE_DIR / "prompts" / "lexicon-scan.md"
LEXICON_FILES = (".claude/dictation-lexicon.md",)  # per project; personal one: CONFIG_DIR / "lexicon.md"
MODES = ("clean", "structure", "raw")


SETTING_PROBLEMS: list[str] = []  # settings that could not be used; the service logs them, doctor shows them


def _clean(value: str) -> str:
    """A setting's value without quotes, or the " # note" after it (systemd would keep the note)."""
    value = re.sub(r"(^|\s+)#.*$", "", value.strip())
    return value[1:-1] if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'" else value


def read_settings_file(path: Path) -> dict[str, str]:
    """The DICTATE_* lines of the settings file. The service, tray and commands all read it here (D-DIC-001)."""
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return {}
    pairs = (line.split("=", 1) for line in lines if line.strip().startswith("DICTATE_") and "=" in line)
    return {name.strip(): _clean(value) for name, value in pairs}


_FILE = read_settings_file(CONFIG_DIR / "env")


_USED: dict[str, str] = {}  # each setting as it was read, for in_use()


def env(name: str, default: str) -> str:
    """A DICTATE_* setting: a variable set for this command, else the settings file, else the default."""
    full = f"DICTATE_{name}"
    value = _clean(os.environ[full]) if full in os.environ else _FILE.get(full, default)
    if name != "ANTHROPIC_API_KEY":
        _USED[name] = value
    return value


def in_settings_file(name: str) -> bool:
    """Whether the settings file gives a DICTATE_* setting a value."""
    return bool(_FILE.get(f"DICTATE_{name}"))


def number(name: str, default: float) -> float:
    """A setting that must be a number of zero or more. A wrong one falls back, so it never stops the service."""
    value = env(name, str(default))
    try:
        n = float(value)
        if math.isfinite(n) and n >= 0:
            return n
    except ValueError:
        pass
    SETTING_PROBLEMS.append(f"DICTATE_{name} should be a number, not {value!r}; using {default:g}")
    return default


def choice(name: str, default: str, *others: str) -> str:
    """A setting with a fixed set of values."""
    value = env(name, default)
    if value in (default, *others):
        return value
    SETTING_PROBLEMS.append(f"DICTATE_{name} should be {', '.join((default, *others))}, not {value!r}; using {default}")
    return default


def switch(name: str, default: bool) -> bool:
    """A setting that is on or off."""
    value = env(name, "1" if default else "0").lower()
    if value in ("1", "on", "true", "yes"):
        return True
    if value in ("0", "off", "false", "no"):
        return False
    SETTING_PROBLEMS.append(f"DICTATE_{name} should be 1 or 0, not {value!r}; using {int(default)}")
    return default


def api_address(default: str) -> str:
    """Where Claude is asked. The key goes there, so it is https, or a program on this computer."""
    value = env("API_URL", default)
    if re.fullmatch(r"https://[^\s/]\S*|http://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?(/\S*)?", value, re.I):
        return value
    SETTING_PROBLEMS.append(f"DICTATE_API_URL should start with https://; using {default}")
    return default


EFFORTS = ("low", "medium", "high", "xhigh", "max", "off")

# Speech to text
WHISPER_MODEL = env("WHISPER_MODEL", "small.en")       # or large-v3-turbo, distil-large-v3.5
WHISPER_DEVICE = choice("WHISPER_DEVICE", "cpu", "cuda", "auto")
WHISPER_COMPUTE = env("WHISPER_COMPUTE", "int8")
WHISPER_THREADS = int(number("WHISPER_THREADS", os.cpu_count() or 4))
WHISPER_BEAM = max(1, int(number("BEAM", 1)))
LANGUAGE = env("LANGUAGE", "en")                       # "" = auto-detect (multilingual models)

# Recording
SOURCE = env("SOURCE", "")                             # PipeWire node name; "" = default source
MAX_SECONDS = number("MAX_SECONDS", 180) or 180.0
AUTOSTOP_SECONDS = number("AUTOSTOP_SECONDS", 1.5)     # pause length that ends a recording; 0 = never
SPEECH_LEVEL = number("SPEECH_LEVEL", 0.012)           # RMS above this counts as speech
SILENT_PEAK = 0.0005                                   # a whole recording below this is a dead mic

# Cleanup
API_URL = api_address("https://api.anthropic.com")  # not ANTHROPIC_BASE_URL: that is Claude Code's
CLAUDE_MODEL = env("CLAUDE_MODEL", "claude-haiku-5-5")          # clean mode: fast and cheap
# Structure mode reorganises what you said, which Haiku got wrong too often (repeating the lead as
# bullets, adding things you never said). In a replay of 19 real dictations Sonnet 5.5 at high effort
# had no repeats and a third fewer added words, at about the same speed (~2.5 s), for ~1.2 cents each.
STRUCTURE_MODEL = env("STRUCTURE_MODEL", "claude-sonnet-5-5")
STRUCTURE_EFFORT = choice("STRUCTURE_EFFORT", "high", *EFFORTS)  # "off": no reasoning, fastest
# Technical wording (`dictate tech on`): plain descriptions become the engineering terms the project uses.
# In a replay of 9 plain-language dictations against drafted lexicons, Haiku added diagnoses and fixes
# nobody said; Sonnet 5.5 with reasoning off translated faithfully in about 1 s.
TECH_MODEL = env("TECH_MODEL", "claude-sonnet-5-5")             # clean mode with technical wording
TECH_EFFORT = choice("TECH_EFFORT", "off", *EFFORTS)            # "off": no reasoning, fastest
SCAN_MODEL = env("SCAN_MODEL", "claude-opus-5-5")               # drafts the lexicon (`dictate lexicon scan`)
SCAN_EFFORT = choice("SCAN_EFFORT", "high", *EFFORTS)

# Delivery
DELIVERY = choice("DELIVERY", "paste", "type", "clipboard")
PASTE_KEYS = choice("PASTE_KEYS", "auto", "ctrl+v", "ctrl+shift+v", "shift+insert")
PASTE_KEYS_FALLBACK = choice("PASTE_KEYS_FALLBACK", "ctrl+shift+v", "ctrl+v", "shift+insert")  # auto without kdotool
RICH_PASTE = switch("RICH_PASTE", True)                # also offer text/html: real lists and bold in editors
RESTORE_CLIPBOARD = switch("RESTORE_CLIPBOARD", False)
FOCUS = choice("FOCUS", "restore", "warn", "off")      # if you switched windows meanwhile
CONFIRM = switch("CONFIRM", True)                      # preview default if `dictate preview` was never set

# Feedback and records
NOTIFY_LEVEL = choice("NOTIFY", "all", "results", "errors", "none")
HISTORY = switch("HISTORY", True)
HISTORY_DAYS = number("HISTORY_DAYS", 90)               # older dictations are deleted; 0 = never
KEEP_AUDIO = switch("KEEP_AUDIO", False)
PROJECT_MAX_AGE_H = number("PROJECT_MAX_AGE_HOURS", 24)


env("PROJECT", "")  # read again for each dictation, and noted here for in_use()


def in_use() -> dict[str, str]:
    """Every setting this program read, but the key, so doctor can tell when the service has older ones."""
    return dict(_USED)


def private_dir(path: Path) -> Path:
    """Makes a folder only you can open. Refuses one that someone else made, as they could under /tmp."""
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    st = path.stat()
    if st.st_uid != os.getuid():
        raise PermissionError(f"{path} belongs to another user")
    if st.st_mode & 0o077:
        path.chmod(0o700)
    return path


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", file=sys.stderr, flush=True)


# ---------------------------------------------- settings you switch at runtime
# Each lives in its own small file under STATE_DIR, so the CLI, the tray and the daemon share them.

def _read(name: str) -> str | None:
    try:
        return (STATE_DIR / name).read_text().strip()
    except OSError:
        return None


def _write(name: str, value: str) -> None:
    private_dir(STATE_DIR)
    (STATE_DIR / name).write_text(value + "\n")


def preview_enabled() -> bool:
    v = _read("preview")
    return CONFIRM if v is None else v != "off"


def autostop_enabled() -> bool:
    return AUTOSTOP_SECONDS > 0 and _read("autostop") != "off"


def tech_enabled() -> bool:
    return _read("tech") == "on"


@dataclass(frozen=True)
class Switch:
    """A setting you turn on and off. The command and the tray follow SWITCHES.

    A new one also needs its key in Defaults and defaults(), and in the service's Status and Daemon.status()."""
    name: str
    label: str  # in the tray's menu
    enabled: Callable[[], bool]
    on_text: str
    off_text: str

    def set(self, value: str) -> str:
        """Takes on, off or toggle, and returns what to tell the user."""
        _write(self.name, "on" if value == "on" or (value == "toggle" and not self.enabled()) else "off")
        return self.text()

    def text(self) -> str:
        """What the switch does as it is now."""
        return self.on_text if self.enabled() else self.off_text


SWITCHES = {s.name: s for s in (
    Switch("preview", "Show preview before pasting", preview_enabled,
           "Preview on: you review each dictation.", "Preview off: dictations paste directly."),
    Switch("autostop", "Stop automatically after a pause", autostop_enabled,
           f"Auto-stop on: recording ends after a {AUTOSTOP_SECONDS:g} s pause.",
           "Auto-stop off: press the hotkey to stop." if AUTOSTOP_SECONDS else
           "Auto-stop off: DICTATE_AUTOSTOP_SECONDS is 0."),
    Switch("tech", "Technical wording (use the project's terms)", tech_enabled,
           "Technical wording on: plain descriptions become the project's terms.",
           "Technical wording off: your words are kept as you said them."),
)}


def default_mode() -> str:
    v = _read("mode")
    return v if v in MODES else "clean"


def set_mode(value: str) -> str:
    """Takes a mode, or "next" for the one after the default, and returns it."""
    m = MODES[(MODES.index(default_mode()) + 1) % len(MODES)] if value == "next" else value
    _write("mode", m)
    return m


class Defaults(TypedDict):
    """What the next dictation gets, unless it is started with something else. One key for each switch, and the mode."""
    mode: str
    preview: bool
    autostop: bool
    tech: bool


def defaults() -> Defaults:
    return {"mode": default_mode(), "preview": preview_enabled(), "autostop": autostop_enabled(),
            "tech": tech_enabled()}
