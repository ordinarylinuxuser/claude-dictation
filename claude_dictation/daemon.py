"""The background service: one recording at a time, finished recordings processed in order.

Each dictation is a Job with its own notification bubble. You can start the next recording while
the previous one is still being transcribed or tidied up; a single worker handles them in order.
"""
from __future__ import annotations

import itertools
import json
import os
import queue
import signal
import socket
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import history, windows
from .audio import Recorder, peak_level
from .cleanup import Cleaner
from .config import (APP, DELIVERY, HISTORY, KEEP_AUDIO, MAX_SECONDS, RUNTIME, SILENT_PEAK, SOCK,
                     SETTING_PROBLEMS, WHISPER_MODEL, autostop_enabled, default_mode, in_use, log, preview_enabled,
                     private_dir, tech_enabled)
from .deliver import deliver
from .notify import Notifier, describe
from .project import lexicon_files, project_context, resolve_project
from .transcribe import Transcriber

SHORTEST = 0.4  # seconds; less than this was a slip of the finger
STAGE_TEXT = {"transcribing": "transcribing", "cleaning": "tidying up", "reviewing": "waiting for your review",
              "delivering": "pasting"}


@dataclass
class Job:
    id: int
    mode: str
    project: str | None
    show_preview: bool
    autostop: bool
    tech: bool
    wav: Path
    recorder: Recorder
    notify: Notifier = field(default_factory=Notifier)
    duration: float = 0.0
    target_window: str | None = None


class NoPreview(Exception):
    """The preview could not be shown, so nobody has seen the text."""


def review(raw: str, cleaned: str, warning: str | None) -> str | None:
    """The optional preview: an editable box. None if you cancel."""
    heard = raw if len(raw) <= 400 else raw[:400] + "…"
    label = ("⚠ " + warning + "\n\n" if warning else "") + \
        "Edit if needed. OK delivers it, Cancel discards it.\n\nHeard: " + heard
    try:
        r = subprocess.run(["kdialog", "--title", "Dictation → Claude", "--geometry", "900x420",
                            "--textinputbox", label, "--", cleaned], capture_output=True, text=True)
    except FileNotFoundError:
        raise NoPreview("kdialog isn't installed") from None
    if r.returncode not in (0, 1):  # 1 is Cancel
        raise NoPreview("kdialog could not open")
    return r.stdout.rstrip("\n") if r.returncode == 0 else None


class Daemon:
    def __init__(self) -> None:
        self.transcribe = Transcriber()
        self.clean = Cleaner()
        self.lock = threading.RLock()
        self.notify = Notifier()          # for setting changes and "paste again"
        self.recording: Job | None = None
        self.jobs: "queue.Queue[Job]" = queue.Queue()
        self.pending = 0                  # finished recordings not yet delivered
        self.current: Job | None = None   # the one the worker is on
        self.stage = ""
        self.last_text: str | None = None
        self._ids = itertools.count(1)
        threading.Thread(target=self._worker, daemon=True).start()

    # ------------------------------------------------------------ recording

    def start(self, mode: str, project: str | None, show_preview: bool | None, tech: bool | None = None) -> str:
        if self.recording:
            return "already recording"
        private_dir(RUNTIME)
        job_id = next(self._ids)
        autostop = autostop_enabled()
        wav = RUNTIME / f"{APP}-{int(time.time() * 1000)}-{job_id}.wav"
        on_pause = (lambda: self.handle({"cmd": "stop", "job": job_id, "auto": True})) if autostop else None
        job = Job(job_id, mode, project, preview_enabled() if show_preview is None else show_preview,
                  autostop, tech_enabled() if tech is None else tech, wav, Recorder(wav, on_pause))
        try:
            job.recorder.start()
        except OSError as e:
            job.notify("error", "Can't record: pw-record isn't installed. Install the pipewire package."
                       if isinstance(e, FileNotFoundError) else f"Can't record: {e}")
            return "cannot record"
        self.recording = job
        timer = threading.Timer(MAX_SECONDS, lambda: self.handle({"cmd": "stop", "job": job_id}))
        timer.daemon = True
        timer.start()
        if mode != "raw":
            self.clean.warm()  # opens the API connection while you talk
        proj = resolve_project(project)
        line = describe(mode, job.show_preview, proj, autostop, job.tech, bool(lexicon_files(proj)))
        if self.pending:
            line += f" · {self.pending} earlier still in progress"
        job.notify("recording", line)
        return "recording"

    def stop(self, job_id: int | None = None, auto: bool = False) -> str:
        job = self.recording
        if not job or (job_id is not None and job.id != job_id):
            return "not recording"
        self.recording = None
        # The window focused now is where you want the text (with auto-stop: where you were dictating).
        job.target_window = windows.active_window()
        ended_early = job.recorder.ended_early
        job.duration = job.recorder.stop()
        if ended_early:
            job.notify("error", "The recording stopped by itself. Check the microphone with: dictate doctor --mic")
            self._discard(job)
            return "cannot record"
        if job.duration < SHORTEST:
            job.notify("too-short", "Hold the recording a little longer.")
            self._discard(job)
            return "too short"
        self.pending += 1
        self.jobs.put(job)
        return "processing"

    def cancel(self) -> str:
        job = self.recording
        if not job:
            return "nothing to cancel"
        self.recording = None
        job.recorder.stop()
        self._discard(job)
        job.notify("cancelled", "Nothing was pasted.")
        return "cancelled"

    def _discard(self, job: Job) -> None:
        if not KEEP_AUDIO:
            job.wav.unlink(missing_ok=True)

    def sweep(self) -> None:
        """Deletes recordings a stopped service left behind."""
        if not KEEP_AUDIO:
            for wav in RUNTIME.glob(f"{APP}-*.wav"):
                wav.unlink(missing_ok=True)

    # ----------------------------------------------------------- processing

    def _worker(self) -> None:
        while True:
            job = self.jobs.get()
            self.current = job
            try:
                self._process(job)
            except Exception as e:  # keep the service alive whatever happens
                import traceback
                log("error: " + "".join(traceback.format_exception(e)))
                job.notify("error", f"{e}. Details: journalctl --user -u {APP}")
            finally:
                self._discard(job)
                with self.lock:
                    self.current, self.stage = None, ""
                    self.pending -= 1

    def _process(self, job: Job) -> None:
        t0 = time.monotonic()
        if peak_level(job.wav) < SILENT_PEAK:
            log(f"job {job.id}: recording is silent")
            job.notify("silent", "The recording is pure silence, so no audio reaches the microphone. "
                                 "In a VM, check that the viewer's recording stream goes to your mic. "
                                 "Test with: dictate doctor --mic")
            return
        project = resolve_project(job.project)
        tech = job.tech and job.mode != "raw"
        context, terms = project_context(project, tech)
        line = describe(job.mode, job.show_preview, project, tech=tech, lexicon=bool(lexicon_files(project)))
        self.stage = "transcribing"
        job.notify("transcribing", f"{job.duration:.0f} s of audio · {line}")
        raw = self.transcribe(job.wav, terms)
        t1 = time.monotonic()
        if not raw:
            log(f"job {job.id}: no speech recognised")
            job.notify("no-speech", "Speak a little closer to the mic, or check it with: dictate doctor --mic")
            return
        # From here on there are words, so the history gets its row whatever fails.
        row = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "project": str(project or ""), "mode": job.mode, "tech": tech,
               "audio_s": round(job.duration, 2), "stt_s": round(t1 - t0, 2), "cleanup_s": None,
               "whisper": WHISPER_MODEL, "claude": None, "raw": raw, "cleaned": None, "final": None, "warning": None,
               "delivery": None, "error": None}
        try:
            self._tidy(job, row, context, line)
            self._hand_over(job, row)
        except Exception as e:
            row["error"] = str(e)
            raise RuntimeError(f"{e}. What you said is in the history" if HISTORY else str(e)) from e
        finally:
            history.append(row)

    def _tidy(self, job: Job, row: dict, context: str, line: str) -> None:
        """Has Claude turn the words into the prompt, and notes the result in the row."""
        if job.mode != "raw":
            self.stage = "cleaning"
            job.notify("cleaning", line)
        t = time.monotonic()
        row["cleaned"], row["warning"] = self.clean(row["raw"], context, job.mode, row["tech"])
        row["cleanup_s"] = round(time.monotonic() - t, 2)
        row["claude"] = self.clean.last_model if job.mode != "raw" else None
        log(f"job {job.id}: stt {row['stt_s']}s, cleanup {row['cleanup_s']}s ({row['claude']}"
            f"{', tech' if row['tech'] else ''}), project={row['project'] or None}")

    def _hand_over(self, job: Job, row: dict) -> None:
        """Shows the text if you review first, and puts it in your window."""
        text, warning, how = row["cleaned"], row["warning"], DELIVERY
        if not text.strip():
            job.notify("nothing", "Only filler words, so there is nothing to paste.")
            return
        if job.show_preview:
            self.stage = "reviewing"
            job.notify("review", "Edit if needed, then OK to paste.")
            try:
                text = review(row["raw"], text, warning)
            except NoPreview as e:  # text you have not seen is never pasted
                how, warning = "clipboard", f"No preview: {e}. The text is on the clipboard, not pasted."
            else:
                warning = None  # you saw it in the preview
            if not text or not text.strip():
                job.notify("cancelled", "Discarded in the preview.")
                return
        row["final"] = self.last_text = text
        self.stage = "delivering"
        row["delivery"] = deliver(text, how, job.notify, job.target_window)
        if warning:
            job.notify("check", warning)
        elif row["delivery"] == "pasted":
            job.notify("pasted", text)

    def repaste(self) -> str:
        """Pastes the last dictation again into whatever window is focused now."""
        text = self.last_text or history.last_text()
        if not text:
            self.notify("nothing", "No dictation yet.")
            return "nothing to paste"
        threading.Thread(target=self._repaste, args=(text,), daemon=True).start()
        return "pasting"

    def _repaste(self, text: str) -> None:
        if deliver(text, DELIVERY, self.notify) == "pasted":
            self.notify("pasted", text)

    # ------------------------------------------------------------ interface

    def status(self) -> dict:
        rec, cur = self.recording, self.current
        state = "recording" if rec else "processing" if self.pending else "idle"
        job = rec or cur
        return {
            "state": state, "stage": self.stage, "stage_text": STAGE_TEXT.get(self.stage, ""),
            "pending": self.pending,
            "mode": job.mode if job else default_mode(), "default_mode": default_mode(),
            "preview": job.show_preview if job else preview_enabled(),
            "autostop": rec.autostop if rec else autostop_enabled(),
            "tech": job.tech if job else tech_enabled(), "default_tech": tech_enabled(),
            "lexicon": bool(lexicon_files(resolve_project())),
            "seconds": round(rec.recorder.seconds) if rec else 0,
            "project": str(resolve_project() or ""), "whisper": WHISPER_MODEL,
            "recording": bool(rec), "busy": bool(self.pending), "settings": in_use(),
        }

    def handle(self, req: dict) -> str:
        with self.lock:
            cmd = req.get("cmd")
            if cmd == "toggle":
                if self.recording:
                    return self.stop()
                return self.start(req.get("mode") or default_mode(), req.get("project"), req.get("preview"),
                                  req.get("tech"))
            if cmd == "start":
                return self.start(req.get("mode") or default_mode(), req.get("project"), req.get("preview"),
                                  req.get("tech"))
            if cmd == "stop":
                return self.stop(req.get("job"), req.get("auto", False))
            if cmd == "cancel":
                return self.cancel()
            if cmd == "repaste":
                return self.repaste()
            if cmd == "status":
                return json.dumps(self.status())
            if cmd == "notice":  # settings changed from the CLI or tray: reuse the service's bubble
                self.notify(req.get("state", "setting"), req.get("body", ""))
                return "ok"
            return f"unknown command {cmd!r}"

    def serve(self) -> None:
        private_dir(RUNTIME)
        self.sweep()
        SOCK.unlink(missing_ok=True)
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(str(SOCK))
        os.chmod(SOCK, 0o600)
        srv.listen(8)
        log(f"listening on {SOCK}")
        for problem in SETTING_PROBLEMS:
            log(problem)
        signal.signal(signal.SIGTERM, lambda *_: (SOCK.unlink(missing_ok=True), self.sweep(), sys.exit(0)))
        while True:
            conn, _ = srv.accept()
            with conn:
                try:
                    req = json.loads(conn.recv(65536).decode() or "{}")
                    conn.sendall(self.handle(req).encode())
                except Exception as e:
                    conn.sendall(f"error: {e!r}".encode())
