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
import traceback
from dataclasses import dataclass, field
from pathlib import Path

from . import history, windows
from .audio import Recorder, peak_level
from .cleanup import Cleaner
from .config import (
    APP,
    DELIVERY,
    HISTORY,
    KEEP_AUDIO,
    MAX_SECONDS,
    RUNTIME,
    SETTING_PROBLEMS,
    SILENT_PEAK,
    SOCK,
    WHISPER_MODEL,
    autostop_enabled,
    default_mode,
    defaults,
    in_use,
    log,
    preview_enabled,
    private_dir,
    tech_enabled,
)
from .deliver import deliver
from .ipc import Request, Status
from .notify import Notifier, describe
from .project import lexicon_files, project_context, resolve_project
from .transcribe import Transcriber

SHORTEST = 0.4  # seconds; less than this was a slip of the finger
STAGE_TEXT = {"transcribing": "transcribing", "cleaning": "tidying up", "reviewing": "waiting for your review",
              "delivering": "pasting"}


@dataclass
class Job:
    """One dictation. What was chosen when it started holds until it is done."""
    id: int
    mode: str
    project: Path | None
    show_preview: bool
    autostop: bool
    tech: bool
    wav: Path
    recorder: Recorder
    notify: Notifier = field(default_factory=Notifier)
    duration: float = 0.0
    target_window: str | None = None
    limit: threading.Timer | None = None  # ends a recording that is too long
    announced: threading.Event = field(default_factory=threading.Event)  # its first notification is out
    recorded: threading.Event = field(default_factory=threading.Event)   # the recording is closed, and can be read
    usable: bool = False  # there is something to transcribe
    cancelled: bool = False    # what is heard goes to the history, and nowhere else
    handed_over: bool = False  # it is being pasted, so it is too late to cancel
    dialog: subprocess.Popen[str] | None = None  # the preview, while it is open
    answer: queue.SimpleQueue = field(default_factory=queue.SimpleQueue)  # Claude's, or why there is none


class NoPreview(Exception):
    """The preview could not be shown, so nobody has seen the text."""


class Cancelled(Exception):
    """You cancelled this dictation while it was worked on."""


def review(raw: str, cleaned: str, warning: str | None, job: Job) -> str | None:
    """The optional preview: an editable box. None if you discard the text there."""
    heard = raw if len(raw) <= 400 else raw[:400] + "…"
    label = ("⚠ " + warning + "\n\n" if warning else "") + \
        "Edit if needed. OK delivers it, Cancel discards it.\n\nHeard: " + heard
    try:
        job.dialog = subprocess.Popen(["kdialog", "--title", "Dictation → Claude", "--geometry", "900x420",
                                       "--textinputbox", label, "--", cleaned],
                                      stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    except FileNotFoundError:
        raise NoPreview("kdialog isn't installed") from None
    with job.dialog as dialog:
        if job.cancelled:  # just before it opened, so cancel() saw no dialog to close
            dialog.terminate()
        text = dialog.communicate()[0]
    if job.cancelled:
        raise Cancelled
    if dialog.returncode not in (0, 1):  # 1 is Cancel
        raise NoPreview("kdialog could not open")
    return text.rstrip("\n") if dialog.returncode == 0 else None


class Daemon:
    """The service. self.lock guards the state below, and is never held while another program runs."""

    def __init__(self) -> None:
        self.transcribe = Transcriber()
        self.clean = Cleaner()
        self.lock = threading.RLock()
        self.notify = Notifier()          # for setting changes and "paste again"
        self.recording: Job | None = None
        self.jobs: queue.Queue[Job] = queue.Queue()
        self.unfinished: list[Job] = []   # recorded, and not yet worked off; the newest is last
        self.current: Job | None = None   # the one the worker is on
        self.stage = ""
        self.last_text: str | None = None
        self._ids = itertools.count(1)
        threading.Thread(target=self._worker, daemon=True).start()

    @property
    def pending(self) -> int:
        return len(self.unfinished)

    # ------------------------------------------------------------ recording

    def start(self, mode: str, project: str | None, show_preview: bool | None, tech: bool | None = None) -> str:
        """Starts a recording, unless there is one."""
        with self.lock:
            if self.recording:
                return "already recording"
            private_dir(RUNTIME)
            job_id = next(self._ids)
            autostop = autostop_enabled()
            wav = RUNTIME / f"{APP}-{int(time.time() * 1000)}-{job_id}.wav"
            on_pause = (lambda: self.stop(job_id)) if autostop else None
            job = Job(job_id, mode, resolve_project(project),
                      preview_enabled() if show_preview is None else show_preview, autostop,
                      tech_enabled() if tech is None else tech, wav, Recorder(wav, on_pause))
            failure: str | None = None
            try:
                job.recorder.start()
            except OSError as e:
                failure = ("pw-record isn't installed. Install the pipewire package."
                           if isinstance(e, FileNotFoundError) else str(e))
            else:
                self.recording, earlier = job, self.pending
                job.limit = threading.Timer(MAX_SECONDS, self.stop, (job_id,))
                job.limit.daemon = True
                job.limit.start()
        if failure:
            job.notify("error", f"Can't record: {failure}")
            return "cannot record"
        line = describe(mode, job.show_preview, job.project, autostop, job.tech, bool(lexicon_files(job.project)))
        job.notify("recording", line + (f" · {earlier} earlier still in progress" if earlier else ""))
        job.announced.set()
        return "recording"

    def _take(self, job_id: int | None, queue_it: bool) -> Job | None:
        """Ends the recording as far as the state goes. job_id: only that one, for a late timer or pause."""
        with self.lock:
            job = self.recording
            if not job or (job_id is not None and job.id != job_id):
                return None
            self.recording = None
            if queue_it:  # here, so recordings are worked on in the order they were made
                self.unfinished.append(job)
                self.jobs.put(job)
        if job.limit:
            job.limit.cancel()
        return job

    def stop(self, job_id: int | None = None) -> str:
        """Ends the recording, and has the worker take it from there."""
        job = self._take(job_id, queue_it=True)
        if not job:
            return "not recording"
        try:
            # The window focused now is where you want the text (with auto-stop: where you were dictating).
            job.target_window = windows.active_window()
            ended_early = job.recorder.ended_early
            job.duration = job.recorder.stop()
            job.announced.wait(5)  # so "Recording" never replaces a later notification
            if ended_early:
                job.notify("error", "The recording stopped by itself. Check the microphone with: dictate doctor --mic")
                return "cannot record"
            if job.duration < SHORTEST:
                job.notify("too-short", "Hold the recording a little longer.")
                return "too short"
            if job.mode != "raw":
                self.clean.warm()  # opens the connection while Whisper works; a longer idle one would be closed
            job.usable = True
            return "processing"
        finally:
            job.recorded.set()

    def cancel(self) -> str:
        """Throws the recording away. With none, it stops the newest dictation that is not being pasted yet."""
        job = self._take(None, queue_it=False)
        if job:
            job.recorder.stop()
            self._discard(job)
            job.announced.wait(5)
            job.notify("cancelled", "Nothing was pasted.")
            return "cancelled"
        with self.lock:
            job = self._cancellable()
            if not job:
                return "nothing to cancel"
            job.cancelled = True
        job.answer.put(Cancelled())
        if job.dialog:
            job.dialog.terminate()
        kept = " What was heard goes to the history." if HISTORY else ""
        job.notify("cancelled", f"Nothing was pasted.{kept}", last=True)
        return "cancelled"

    def _cancellable(self) -> Job | None:
        """The newest dictation that is worked on, and not being pasted yet."""
        return next((job for job in reversed(self.unfinished) if not (job.cancelled or job.handed_over)), None)

    def _go_on(self, job: Job, to_paste: bool = False) -> None:
        """Raises Cancelled if you cancelled it. to_paste: from here on you can't."""
        with self.lock:
            if job.cancelled:
                raise Cancelled
            job.handed_over = to_paste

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
        try:
            self.transcribe.load()  # here, so a recording can start while the model loads
        except Exception as e:  # said again, to the user, with the first dictation
            log(f"the speech model did not load: {e}")
        while True:
            job = self.jobs.get()
            self.current = job
            try:
                job.recorded.wait()
                if job.usable:
                    self._process(job)
            except Exception as e:  # keep the service alive whatever happens
                self._failed(job.notify, e)
            finally:
                self._discard(job)
                with self.lock:
                    self.current, self.stage = None, ""
                    self.unfinished.remove(job)

    def _process(self, job: Job) -> None:
        t0 = time.monotonic()
        if peak_level(job.wav) < SILENT_PEAK:
            log(f"job {job.id}: recording is silent")
            job.notify("silent", "The recording is pure silence, so no audio reaches the microphone. "
                                 "In a VM, check that the viewer's recording stream goes to your mic. "
                                 "Test with: dictate doctor --mic")
            return
        if job.cancelled and not HISTORY:
            return
        project = job.project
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
        row: history.Row = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "project": str(project or ""), "mode": job.mode, "tech": tech,
            "audio_s": round(job.duration, 2), "stt_s": round(t1 - t0, 2), "cleanup_s": None,
            "whisper": WHISPER_MODEL, "claude": None, "raw": raw, "cleaned": None, "final": None, "warning": None,
            "delivery": None, "error": None}
        failure = None
        try:
            self._go_on(job)
            self._tidy(job, row, context, line)
            self._go_on(job)
            self._hand_over(job, row)
        except Cancelled:
            log(f"job {job.id}: cancelled")
        except Exception as e:
            failure = e
            row["error"] = str(e)
        kept = history.append(row)
        if failure:
            self._failed(job.notify, failure,
                         "What you said is in the history. " if kept else f"What you said: {raw}. ")

        elif job.cancelled and HISTORY and not kept:
            job.notify("error", "What you said could not be kept in the history. To find out more: dictate doctor")

    def _failed(self, notify: Notifier, e: Exception, words: str = "") -> None:
        """Logs a failure and tells the user. words: for the user only, as the journal keeps what it gets."""
        log("error: " + "".join(traceback.format_exception(e)))
        notify("error", f"{str(e).rstrip('.')}. {words}To find out more: dictate doctor")

    def _tidy(self, job: Job, row: history.Row, context: str, line: str) -> None:
        """Has Claude turn the words into the prompt, and notes the result in the row."""
        if job.mode != "raw":
            self.stage = "cleaning"
            job.notify("cleaning", line)
        t = time.monotonic()
        threading.Thread(target=self._ask, args=(job, row["raw"], context, row["tech"]), daemon=True).start()
        answer = job.answer.get()
        if isinstance(answer, Exception):
            raise answer
        row["cleaned"], row["warning"], model = answer
        row["cleanup_s"] = round(time.monotonic() - t, 2)
        row["claude"] = model if job.mode != "raw" else None
        log(f"job {job.id}: stt {row['stt_s']}s, cleanup {row['cleanup_s']}s ({row['claude']}"
            f"{', tech' if row['tech'] else ''}), project={row['project'] or None}")

    def _ask(self, job: Job, raw: str, context: str, tech: bool) -> None:
        """Runs beside the worker, which leaves it behind when you cancel: the next dictation need not wait for it."""
        try:
            job.answer.put((*self.clean(raw, context, job.mode, tech), self.clean.last_model))
        except Exception as e:
            job.answer.put(e)

    def _hand_over(self, job: Job, row: history.Row) -> None:
        """Shows the text if you review first, and puts it in your window."""
        text, warning, how = row["cleaned"] or "", row["warning"], DELIVERY
        if not text.strip():
            job.notify("nothing", "Only filler words, so there is nothing to paste.")
            return
        if job.show_preview:
            self.stage = "reviewing"
            job.notify("review", "Edit if needed, then OK to paste.")
            try:
                text = review(row["raw"], text, warning, job) or ""
            except NoPreview as e:  # text you have not seen is never pasted
                how, warning = "clipboard", f"No preview: {e}. The text is on the clipboard, not pasted."
            else:
                warning = None  # you saw it in the preview
            if not text.strip():
                job.notify("cancelled", "Discarded in the preview.")
                return
        self._go_on(job, to_paste=True)
        row["final"] = self.last_text = text
        self.stage = "delivering"
        row["delivery"] = deliver(text, how, job.notify, job.target_window, after_dialog=job.show_preview)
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
        try:
            if deliver(text, DELIVERY, self.notify) == "pasted":
                self.notify("pasted", text)
        except Exception as e:  # nobody waits for this thread, so it has to say so itself
            self._failed(self.notify, e)

    # ------------------------------------------------------------ interface

    def status(self, settings: bool = False) -> Status:
        """What the tray shows. settings: also those the service runs with, for doctor."""
        with self.lock:
            rec, job, pending, stage = self.recording, self.recording or self.current, self.pending, self.stage
            can_cancel = bool(rec or self._cancellable())
        now = defaults()
        project = resolve_project()
        shown = job.project if job else project
        answer: Status = {
            "state": "recording" if rec else "processing" if pending else "idle",
            "stage_text": STAGE_TEXT.get(stage, ""), "pending": pending,
            "mode": job.mode if job else now["mode"], "preview": job.show_preview if job else now["preview"],
            "autostop": rec.autostop if rec else now["autostop"],
            "tech": job.tech if job else now["tech"],
            "defaults": now,
            "project": str(shown or ""), "lexicon": bool(lexicon_files(shown)), "can_scan": project is not None,
            "can_cancel": can_cancel, "key": self.clean.key_problem(),
            "seconds": round(rec.recorder.seconds) if rec else 0, "whisper": WHISPER_MODEL,
        }
        if settings:
            answer["settings"] = in_use()
        return answer

    def handle(self, req: Request) -> str:
        """Answers one request from a command or the tray."""
        cmd = req.get("cmd")
        if cmd in ("toggle", "start"):
            if cmd == "toggle" and self.recording:
                return self.stop()
            return self.start(req.get("mode") or default_mode(), req.get("project"), req.get("preview"),
                              req.get("tech"))
        if cmd == "stop":
            return self.stop()
        if cmd == "cancel":
            return self.cancel()
        if cmd == "repaste":
            return self.repaste()
        if cmd == "status":
            return json.dumps(self.status(req.get("settings", False)))
        if cmd == "notice":  # settings changed from the CLI or tray: reuse the service's bubble
            self.notify(req.get("state", "setting"), req.get("body", ""))
            return "ok"
        return f"error: unknown command {cmd!r}"

    def _answer(self, conn: socket.socket) -> None:
        """One request and one reply. A client that is slow, or that left, bothers nobody else."""
        with conn:
            try:
                conn.settimeout(5)
                req = json.loads(conn.recv(65536).decode() or "{}")
                try:
                    reply = self.handle(req)
                except Exception as e:
                    log("error: " + "".join(traceback.format_exception(e)))
                    reply = f"error: {e}"
                conn.sendall(reply.encode())
            except (OSError, ValueError) as e:
                log(f"a request was not answered: {e!r}")

    def _forget(self) -> None:
        """Clears old dictations from the history: now, and four times a day."""
        while True:
            history.forget_old()
            threading.Event().wait(6 * 3600)

    def serve(self) -> None:
        """Listens for requests until the service is stopped."""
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
        threading.Thread(target=self._forget, daemon=True).start()
        if default_mode() != "raw":
            self.clean.warm()  # so the tray says at once when the key is refused

        def end(*_: object) -> None:
            SOCK.unlink(missing_ok=True)
            self.sweep()
            sys.exit(0)

        signal.signal(signal.SIGTERM, end)
        while True:
            conn, _ = srv.accept()
            threading.Thread(target=self._answer, args=(conn,), daemon=True).start()
