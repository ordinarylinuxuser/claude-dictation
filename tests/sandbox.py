"""Import this before claude_dictation: it points every path at a throwaway folder, away from your settings.

It also offers stand-ins for the programs dictation runs. Each writes its call to a log, one line per call.
"""
import atexit
import io
import os
import shutil
import stat
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(tempfile.mkdtemp(prefix="dictate-tests-"))
atexit.register(shutil.rmtree, ROOT, ignore_errors=True)
for name in [n for n in os.environ if n.startswith("DICTATE_") or n in ("ANTHROPIC_API_KEY", "CLAUDE_PROJECT_DIR")]:
    del os.environ[name]
for var, rel in (("HOME", "home"), ("XDG_CONFIG_HOME", "home/.config"), ("XDG_STATE_HOME", "home/.local/state"),
                 ("XDG_DATA_HOME", "home/.local/share"), ("XDG_RUNTIME_DIR", "run")):
    (ROOT / rel).mkdir(parents=True, exist_ok=True)
    os.environ[var] = str(ROOT / rel)
os.chmod(ROOT / "run", 0o700)
REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))


class Programs:
    """A folder of stand-in programs that is the whole PATH, apart from a few basic tools."""

    BASIC = ("bash", "sh", "cat", "timeout", "env", "sleep", "sed")

    def __init__(self, tools: tuple[str, ...] = (), **scripts: str) -> None:
        self.dir = Path(tempfile.mkdtemp(dir=ROOT))
        self.log = self.dir / "calls.log"
        for tool in (*self.BASIC, *tools):
            (self.dir / tool).symlink_to(shutil.which(tool, path="/usr/bin:/bin"))
        for name, body in scripts.items():
            self.add(name.replace("_", "-"), body)

    def add(self, name: str, body: str = "") -> None:
        """body: bash, with the call's arguments in "$@"."""
        path = self.dir / name
        path.unlink(missing_ok=True)  # it may be a link to the real program: never write through it
        path.write_text(f'#!/usr/bin/bash\nprintf "%s\\n" "{name} $*" >>"{self.log}"\n{body}\n')
        path.chmod(path.stat().st_mode | stat.S_IXUSR)

    def calls(self, name: str = "") -> list[str]:
        lines = self.log.read_text().splitlines() if self.log.exists() else []
        return [line for line in lines if line.startswith(name)]

    def __enter__(self) -> "Programs":
        self._path = os.environ["PATH"]
        os.environ["PATH"] = str(self.dir)
        return self

    def __exit__(self, *_) -> None:
        os.environ["PATH"] = self._path


def output(call, *args) -> tuple[object, str]:
    """(what the call returned, what it printed)."""
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(out):
        result = call(*args)
    return result, out.getvalue()
