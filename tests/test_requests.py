"""The service's socket, and that nothing slow holds up the rest."""
import json
import socket
import threading
import unittest
from types import SimpleNamespace
from unittest import mock

import sandbox
from claude_dictation import cli, config, daemon, ipc, transcribe
from service import Service, until


class Listening:
    """A Service that also answers on its socket, as the real one does."""

    def __init__(self, **more) -> None:
        self.service = Service(**more)

    def __enter__(self) -> Service:
        s = self.service.__enter__()
        with mock.patch.object(daemon.signal, "signal"):  # only a main thread may set one
            self.thread = threading.Thread(target=s.daemon.serve, daemon=True)
            self.thread.start()
            until(lambda: ipc.status() is not None)
        return s

    def __exit__(self, *_) -> None:
        self.service.__exit__()
        config.SOCK.unlink()  # its thread lives on, and must not answer for the next test


def leave_early(request: bytes = b'{"cmd": "status"}') -> None:
    with socket.socket(socket.AF_UNIX) as c:
        c.connect(str(config.SOCK))
        c.sendall(request)


class Requests(unittest.TestCase):
    def test_a_client_that_leaves_or_talks_nonsense_does_no_harm(self):
        with Listening() as s, mock.patch.object(s.daemon, "handle", side_effect=lambda req: "x" * 10_000_000):
            for request in (b'{"cmd": "status"}', b"", b"not json"):
                leave_early(request)
            silent = socket.socket(socket.AF_UNIX)  # connects, and never asks anything
            self.addCleanup(silent.close)
            silent.connect(str(config.SOCK))
            s.daemon.handle.side_effect = None
            s.daemon.handle.return_value = "still here"
            self.assertEqual(ipc.request({"cmd": "status"}, 2), "still here")

    def test_a_slow_desktop_does_not_hold_up_an_answer(self):
        with Listening(programs={"notify_send": "sleep 0.5; echo 7"}) as s:
            starting = threading.Thread(target=ipc.request, args=({"cmd": "start"},))
            starting.start()
            until(lambda: s.daemon.recording)
            self.assertEqual(json.loads(ipc.request({"cmd": "status"}, 0.3))["state"], "recording")
            starting.join()

    def test_slow_is_not_the_same_as_not_running(self):
        with Listening() as s, sandbox.Programs(notify_send="echo 7"):
            go = threading.Event()
            self.addCleanup(go.set)
            with mock.patch.object(s.daemon, "handle", lambda req: go.wait(5) and "late"), \
                    mock.patch.object(ipc.request, "__defaults__", (0.1,)):
                code, text = sandbox.output(ipc.send, {"cmd": "toggle"})
        self.assertEqual(code, 1)
        self.assertIn("slow to answer", text)
        self.assertNotIn("isn't running", text)

    def test_the_service_clears_the_history_when_it_starts(self):  # DIC-20.4
        cleared = threading.Event()
        with mock.patch.object(daemon.history, "forget_old", cleared.set), Listening() as s:
            self.assertTrue(cleared.wait(5))
            until(lambda: s.claude.warmed)  # which finds out at once when the key is refused: DIC-18.7

    def test_a_wav_that_is_not_there(self):
        for args in (["file"], ["file", "no-such.wav"]):
            with self.subTest(args), self.assertRaises(SystemExit):
                sandbox.output(cli.main, args)

    def test_a_command_that_failed_says_so(self):  # DIC-01.6
        with Listening(programs={"pw_record": None}):
            self.assertEqual(sandbox.output(cli.main, ["toggle"]), (1, "cannot record\n"))
            self.assertEqual(sandbox.output(ipc.send, {"cmd": "dance"})[0], 1)
            self.assertEqual(sandbox.output(cli.main, ["cancel"]), (0, "nothing to cancel\n"))


class OneProject(unittest.TestCase):
    def test_a_dictation_keeps_the_project_it_started_in(self):  # DIC-09.1
        first, second = sandbox.ROOT / "first", sandbox.ROOT / "second"
        with Service() as s, mock.patch.object(daemon, "project_context", return_value=("", [])) as asked:
            for folder in (first, second):
                folder.mkdir(exist_ok=True)
            now = [first]
            with mock.patch.object(daemon, "resolve_project", lambda explicit=None: now[0]):
                s.words = ["words"]
                s.record()
                now[0] = second
                self.assertEqual(s.daemon.status()["project"], str(first))
                s.do("stop")
                s.wait()
            self.assertEqual(asked.call_args.args[0], first)


class Model(unittest.TestCase):
    def test_recording_does_not_wait_for_whisper(self):  # DIC-01.1
        go = threading.Event()
        with mock.patch("service.Hearing.load", lambda self: go.wait(5)), Service() as s:
            s.words = ["said while it loads"]
            s.record()
            s.do("stop")
            self.assertEqual(s.pasted(), [])
            go.set()
            s.wait()
            self.assertEqual(s.clipboard.read_text(), "said while it loads")

    def test_loads_known_files_and_downloads_only_what_is_missing(self):  # the threat model's SEC-SUPPLY
        pinned = transcribe.REVISIONS["small.en"]
        for name, here, asked in (("small.en", True, [(pinned, True)]),
                                  ("small.en", False, [(pinned, True), (pinned, False)]),
                                  ("my/model", True, [(None, True)])):
            with self.subTest(name, here=here):
                calls = []

                def load(_, revision, local_files_only, calls=calls, here=here, **_more):
                    calls.append((revision, local_files_only))
                    if local_files_only and not here:
                        raise FileNotFoundError("not in the cache")
                    return "model"
                with mock.patch.dict("sys.modules", faster_whisper=SimpleNamespace(WhisperModel=load)), \
                        mock.patch.object(transcribe, "WHISPER_MODEL", name):
                    model = transcribe.Transcriber()
                    sandbox.output(model.load)
                self.assertEqual((calls, model.model), (asked, "model"))


if __name__ == "__main__":
    unittest.main()
