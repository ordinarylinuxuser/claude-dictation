"""Starting, stopping, cancelling, and queueing recordings."""
import os
import threading
import unittest
from unittest import mock

import sandbox
from claude_dictation import config, daemon, history, ipc
from service import Claude, Service, until


def audio_left() -> list:
    return list(config.RUNTIME.glob("*.wav"))


class OneKey(unittest.TestCase):
    def test_toggle_starts_stops_and_pastes_without_sending(self):  # DIC-01.1, DIC-01.2
        with Service() as s:
            s.words = ["fix the parser"]
            self.assertEqual(s.do("toggle"), "recording")
            self.assertEqual(s.do("start"), "already recording")
            until(audio_left)
            self.assertEqual(s.do("toggle"), "processing")
            s.wait()
            self.assertEqual(s.clipboard.read_text(), "fix the parser")
            self.assertEqual(s.pasted(), ["ydotool key 29:1 42:1 47:1 47:0 42:0 29:0"])  # Ctrl+Shift+V, and no Enter

    def test_a_slip_of_the_finger(self):  # DIC-01.3
        with Service() as s, mock.patch.object(daemon, "SHORTEST", 60):
            s.record()
            self.assertEqual(s.do("stop"), "too short")
            s.wait()
            self.assertEqual(s.titles()[-1], "Too short")
            self.assertEqual(audio_left(), [])

    def test_the_longest_recording_stops_and_is_used(self):  # DIC-01.4
        with Service() as s, mock.patch.object(daemon, "MAX_SECONDS", 0.1):
            s.words = ["said so far"]
            s.record()
            until(lambda: s.pasted())
            self.assertEqual(s.clipboard.read_text(), "said so far")

    def test_no_service(self):  # DIC-01.5
        with sandbox.Programs(notify_send="echo 7") as p:
            code, text = sandbox.output(ipc.send, {"cmd": "toggle"})
        self.assertEqual(code, 1)
        self.assertIn("systemctl --user start dictate", text)
        self.assertIn("Dictation unavailable", p.calls("notify-send")[0])

    def test_cannot_record(self):  # DIC-01.6
        with Service(programs={"pw_record": None}) as s:
            self.assertEqual(s.do("toggle"), "cannot record")
            self.assertIn("Install the pipewire package", s.programs.calls("notify-send")[-1])
            self.assertEqual(s.daemon.status()["state"], "idle")
        with Service(programs={"pw_record": "exit 1"}) as s:
            s.do("start")
            until(lambda: s.daemon.recording.recorder.ended_early)
            self.assertEqual(s.do("stop"), "cannot record")
            self.assertEqual(s.titles()[-1], "Dictation failed")


class Pause(unittest.TestCase):
    def test_a_pause_after_speech_stops_it(self):  # DIC-02.1
        with Service(sound=(0.001,) * 5 + (0.3,) * 5 + (0.001,) * 20, autostop="on") as s:
            s.words = ["one key press"]
            s.do("start")
            until(lambda: s.pasted())
            self.assertEqual(s.clipboard.read_text(), "one key press")

    def test_off_means_off(self):  # DIC-02.5
        with Service(sound=(0.3,) * 5 + (0.001,) * 20) as s:
            s.record()
            self.assertIsNone(s.daemon.recording.recorder.on_pause)


class Cancel(unittest.TestCase):
    def test_nothing_is_left(self):  # DIC-03.1, DIC-03.2
        with Service() as s:
            s.record()
            self.assertEqual(s.do("cancel"), "cancelled")
            self.assertEqual((audio_left(), s.claude.asked, s.pasted()), ([], [], []))
            self.assertFalse(history.HISTORY_FILE.exists())

    def test_with_nothing_recording(self):  # DIC-03.3
        with Service() as s:
            before = s.daemon.status()
            self.assertEqual(s.do("cancel"), "nothing to cancel")
            self.assertEqual((s.daemon.status(), s.titles()), (before, []))


class Queue(unittest.TestCase):
    def test_in_order_and_a_failure_holds_up_nothing(self):  # DIC-04.1, DIC-04.2, DIC-04.3, DIC-04.4
        go = threading.Event()
        with Service() as s:
            s.words = [lambda: go.wait(5) and "first", RuntimeError("broken"), "third"]
            for _ in range(3):
                s.record()
                s.do("stop")
            s.record()
            self.assertIn("3 earlier still in progress", s.programs.calls("notify-send")[-1])
            s.do("cancel")
            go.set()
            s.wait()
            self.assertEqual([asked[0] for asked in s.claude.asked], ["first", "third"])
            self.assertEqual(len(s.pasted()), 2)
            self.assertIn("Dictation failed", s.titles())
            self.assertEqual(audio_left(), [])  # DIC-05.2


class Audio(unittest.TestCase):
    def test_a_stopped_service_leaves_no_recording(self):  # DIC-05.2
        for keep, left in ((False, 0), (True, 1)):
            with Service() as s, mock.patch.object(daemon, "KEEP_AUDIO", keep):
                wav = config.RUNTIME / "dictate-1-1.wav"
                wav.write_bytes(b"RIFF")
                s.daemon.sweep()
                self.assertEqual(len(audio_left()), left)
                wav.unlink(missing_ok=True)

    def test_raw_mode_asks_nothing_of_anthropic(self):  # DIC-07.4
        with Service(Claude()) as s:
            s.record(mode="raw")
            self.assertEqual(s.claude.warmed, 0)

    def test_the_folder_is_ours_alone(self):  # DIC-05.1
        folder = sandbox.ROOT / "open"
        folder.mkdir(mode=0o755)
        self.assertEqual(config.private_dir(folder).stat().st_mode & 0o777, 0o700)
        with mock.patch.object(os, "getuid", lambda: 12345), self.assertRaises(PermissionError):
            config.private_dir(folder)


if __name__ == "__main__":
    unittest.main()
