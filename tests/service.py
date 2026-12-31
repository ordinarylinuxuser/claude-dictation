"""The real service with stand-ins for the microphone, Whisper, Claude, and the desktop."""
import shlex
import threading
import time
import wave
from unittest import mock

import sandbox
from claude_dictation import config, daemon, deliver
from claude_dictation.audio import RATE

FRONT = "win-1"  # the window in front, to the stand-in kdotool


def write_wav(path, levels, seconds_each: float = 0.1) -> None:
    """A recording whose loudness goes through these levels, 0 to 1."""
    with wave.open(str(path), "wb") as w:
        w.setparams((1, 2, RATE, 0, "NONE", ""))
        for level in levels:
            w.writeframes(int(level * 32767).to_bytes(2, "little") * int(RATE * seconds_each))


class Hearing:
    """Stands in for the Transcriber."""

    def __init__(self, hear) -> None:
        self.hear = hear

    def load(self) -> None: ...

    def __call__(self, wav, terms) -> str:
        return self.hear(wav, terms)


class Claude:
    """Stands in for the Cleaner: returns what the test says, and keeps what it was asked."""

    def __init__(self, reply=None, warning=None) -> None:
        self.reply, self.warning, self.asked, self.warmed, self.last_model = reply, warning, [], 0, "stand-in"
        self.key = ""  # what is wrong with the API key

    def warm(self) -> None:
        self.warmed += 1

    def key_problem(self) -> str:
        return self.key

    def __call__(self, raw, context, mode="clean", tech=False):
        self.asked.append((raw, mode, tech))
        if isinstance(self.reply, Exception):
            raise self.reply
        return (raw if self.reply is None else self.reply), self.warning


class Service:
    """with Service(...) as s: s.say("words") records, stops, and waits until it is worked off."""

    def __init__(self, claude=None, sound=(0.3,) * 5, preview="off", autostop="off", programs=None) -> None:
        self.claude, self.words = claude or Claude(), []
        wav = sandbox.ROOT / f"sound-{time.monotonic_ns()}.wav"
        write_wav(wav, sound)
        self.window = sandbox.ROOT / f"window-{time.monotonic_ns()}"
        self.window.write_text(FRONT)
        window = shlex.quote(str(self.window))
        scripts = {
            "pw_record": f'trap "exit 0" INT; cat {shlex.quote(str(wav))} >"${{@: -1}}"; while :; do sleep 0.02; done',
            "notify_send": "echo 7", "wl_copy": f'cat >"{wav}.clipboard"', "wl_paste": f'cat "{wav}.clipboard"',
            "ydotool": "", "kdialog": "exit 1",
            "kdotool": f'case "$1" in getactivewindow) cat {window};; getwindowclassname) echo konsole;; '
                       f'windowactivate) printf %s "$2" >{window};; getwindowname) echo title;; esac',
            **(programs or {})}
        self.programs = sandbox.Programs(**{k: v for k, v in scripts.items() if v is not None})
        self.clipboard = wav.with_name(wav.name + ".clipboard")
        self.switches = {"preview": preview, "autostop": autostop, "mode": "clean", "tech": "off"}

    def __enter__(self) -> "Service":
        for name in ("history.jsonl", "current-project.json"):
            (config.STATE_DIR / name).unlink(missing_ok=True)
        for name, value in self.switches.items():
            config._write(name, value)
        self.patches = [mock.patch.object(daemon, "Transcriber", lambda: Hearing(self.hear)),
                        mock.patch.object(daemon, "Cleaner", lambda: self.claude),
                        mock.patch.object(daemon, "SHORTEST", 0),
                        mock.patch.object(deliver.time, "sleep", lambda s: None),
                        mock.patch("claude_dictation.clipboard.clip_helper", lambda: None)]
        for p in self.patches:
            p.start()
        self.programs.__enter__()
        self.daemon = daemon.Daemon()
        return self

    def __exit__(self, *_) -> None:
        self.daemon.handle({"cmd": "cancel"})
        self.wait()
        self.programs.__exit__()
        for p in reversed(self.patches):
            p.stop()

    def hear(self, wav, terms) -> str:
        words = self.words.pop(0)
        if callable(words):
            words = words()
        if isinstance(words, Exception):
            raise words
        return words

    def do(self, cmd: str, **more) -> str:
        return self.daemon.handle({"cmd": cmd, **more})

    def say(self, words, **more) -> None:
        self.words.append(words)
        self.record(**more)
        self.do("stop")
        self.wait()

    def record(self, **more) -> None:
        """Starts a recording, and waits until the stand-in microphone has written its sound."""
        assert self.do("start", **more) == "recording"
        wav = self.daemon.recording.wav
        until(lambda: wav.exists() and wav.stat().st_size > 44)

    def wait(self) -> None:
        until(lambda: not self.daemon.pending)

    def titles(self) -> list[str]:
        """The titles of the notifications shown, in order."""
        known = {title for title, _, _ in daemon_notices().values()}
        return [next(t for t in sorted(known, key=len, reverse=True) if f" {t} " in line + " ")
                for line in self.programs.calls("notify-send")]

    def pasted(self) -> list[str]:
        return self.programs.calls("ydotool key")


def daemon_notices() -> dict:
    from claude_dictation.notify import NOTICES
    return NOTICES


REAL_SLEEP = time.sleep


def until(done, seconds: float = 5) -> None:
    end = time.monotonic() + seconds
    while not done():
        if time.monotonic() > end:
            raise AssertionError("waited too long; threads: " + ", ".join(t.name for t in threading.enumerate()))
        REAL_SLEEP(0.005)
