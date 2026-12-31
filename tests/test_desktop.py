"""Pasting into the right window, the clipboard, notifications, and what the tray says."""
import os
import subprocess
import unittest
from unittest import mock

import sandbox
from claude_dictation import cli, clipboard, config, deliver, notify, tray, windows
from service import FRONT, Claude, Service, until


class RightWindow(unittest.TestCase):
    def switched(self, s: Service, to: str = "win-2", words: str = "for the first window") -> None:
        """Speaks, then moves to another window while it is worked on."""
        s.words = [lambda: s.window.write_text(to) and words]
        s.record()
        s.do("stop")
        s.wait()

    def test_goes_back_to_paste_and_returns(self):  # DIC-14.1, DIC-14.2
        with Service() as s:
            self.switched(s)
            moves = [c.split()[-1] for c in s.programs.calls("kdotool windowactivate")]
            self.assertEqual((moves, s.window.read_text(), len(s.pasted())), ([FRONT, "win-2"], "win-2", 1))
            log = s.programs.log.read_text()
            self.assertLess(log.index(f"windowactivate {FRONT}"), log.index("ydotool key"))
            self.assertLess(log.index("ydotool key"), log.index("windowactivate win-2"))

    def test_left_on_the_clipboard(self):  # DIC-14.3, DIC-14.4
        closed = ('case "$1" in getactivewindow) cat {0};; getwindowclassname) echo konsole;; *) exit 1;; esac')
        for focus, gone, says in (("restore", True, "is closed"), ("warn", False, "You switched windows")):
            with self.subTest(focus=focus), Service() as s, mock.patch.object(deliver, "FOCUS", focus):
                if gone:
                    s.programs.add("kdotool", closed.format(s.window))
                self.switched(s)
                self.assertEqual((s.pasted(), s.clipboard.read_text()), ([], "for the first window"))
                self.assertIn(says, s.programs.calls("notify-send")[-1])

    def test_without_kdotool(self):  # DIC-14.5
        with Service(programs={"kdotool": None}) as s:
            self.switched(s)
            self.assertEqual(len(s.pasted()), 1)

    def test_unknown_window_is_not_the_right_window(self):  # DIC-14.1
        with Service(programs={"kdotool": "exit 1"}) as s:
            s.say("words")
            self.assertEqual((s.pasted(), s.clipboard.read_text()), ([], "words"))
            self.assertIn("isn't clear which window", s.programs.calls("notify-send")[-1])

    def test_off_pastes_where_i_am_with_that_windows_key(self):
        with Service() as s, mock.patch.object(deliver, "FOCUS", "off"):
            s.programs.add("kdotool", f'case "$1 $2" in getactivewindow*) cat {s.window};; '
                                      f'*{FRONT}) echo konsole;; *) echo kate;; esac')
            self.switched(s)
            self.assertEqual(s.pasted(), ["ydotool key 29:1 47:1 47:0 29:0"])

    def test_a_kdotool_that_hangs_loses_nothing(self):
        with Service(), mock.patch.object(windows.subprocess, "run",
                                          side_effect=windows.subprocess.TimeoutExpired("kdotool", 2)):
            self.assertFalse(windows.activate(FRONT))


class Paste(unittest.TestCase):
    def test_both_kinds_are_offered(self):  # DIC-15.1, DIC-15.2
        text = "Two things.\n\n1. Run `make`\n2. **Stop**\n\n- a\n  - b"
        kept = sandbox.ROOT / "offered"
        with sandbox.Programs(helper=f'cat >"{kept}"; sleep 0.3', wl_paste=f'cat "{kept}"') as p, \
                mock.patch.object(clipboard, "clip_helper", lambda: str(p.dir / "helper")):
            clipboard.set_clipboard(text)
            until(lambda: kept.exists() and b"</ul>" in kept.read_bytes())
        parts = kept.read_bytes().split(b"\0")
        offered = dict(zip(parts[::2], parts[1::2], strict=False))
        self.assertEqual(offered[b"text/plain;charset=utf-8"].decode(), text)
        for tag in (b"<ol><li>", b"<code>make</code>", b"<strong>Stop</strong>", b"<ul><li>a<ul><li>b"):
            self.assertIn(tag, offered[b"text/html"])

    def test_the_last_dictations_offer_is_not_this_one(self):
        with sandbox.Programs(helper="exit 1", wl_paste="echo text/html",
                              wl_copy=f'cat >"{sandbox.ROOT}/fell-back"') as p, \
                mock.patch.object(clipboard, "clip_helper", lambda: str(p.dir / "helper")):
            clipboard.set_clipboard("new")
        self.assertEqual((sandbox.ROOT / "fell-back").read_text(), "new")

    def test_the_key_for_the_window(self):  # DIC-15.3
        for window_class, keys in (("claude", "29:1 47:1 47:0 29:0"), ("konsole", "29:1 42:1 47:1 47:0 42:0 29:0")):
            with self.subTest(window_class), Service() as s:
                s.programs.add("kdotool", f'[ "$1" = getwindowclassname ] && echo {window_class} || echo {FRONT}')
                s.say("words")
                self.assertEqual(s.pasted(), [f"ydotool key {keys}"])

    def test_when_it_cannot_paste(self):  # DIC-15.4
        for ydotool in (None, "exit 1"):
            with self.subTest(ydotool=ydotool), Service(programs={"ydotool": ydotool}) as s:
                s.say("words")
                self.assertEqual(s.clipboard.read_text(), "words")
                self.assertIn("Copied Paste with Ctrl+Shift+V", s.programs.calls("notify-send")[-1])

    def test_puts_the_old_clipboard_back(self):  # DIC-15.5
        for on, left in ((True, "what was there"), (False, "words")):
            with self.subTest(on), Service() as s, mock.patch.object(deliver, "RESTORE_CLIPBOARD", on):
                s.clipboard.write_text("what was there")
                s.say("words")
                self.assertEqual(s.clipboard.read_text(), left)

    def test_typed_text_has_no_enter(self):  # DIC-01.2
        typed = sandbox.ROOT / "typed"
        with Service(Claude('print("a\\n")\n\ntwo'), programs={"ydotool": f'cat >"{typed}"'}) as s, \
                mock.patch("claude_dictation.daemon.DELIVERY", "type"):
            s.say("words")
            self.assertEqual(s.programs.calls("ydotool"), ["ydotool type --key-delay 3 --escape=0 --file=-"])
            self.assertEqual(typed.read_text(), r'print("a\n") two')

    def test_nothing_a_terminal_would_act_on(self):
        for given, left in (("a\x1b[201~rm\x07", "a[201~rm"), ("a\r\nb\rc\td", "a\nb\nc\td"), ("é\x9b1m—ok", "é1m—ok"),
                            ("a\u202eb\U000e0041c\u200b", "abc"), ("👩\u200d💻", "👩\u200d💻"),
                            ("a\U000e0101b\u3164c", "abc"), ("❤\ufe0f", "❤\ufe0f")):
            self.assertEqual(deliver.plain_text(given), left)


class Notifications(unittest.TestCase):
    def test_one_that_changes_and_says_what_is_on(self):  # DIC-17.1, DIC-17.2
        with Service() as s:
            s.say("words", project=str(sandbox.ROOT))
            shown = s.programs.calls("notify-send")
            self.assertEqual(s.titles(), ["Recording", "Transcribing", "Tidying up", "Pasted"])
            self.assertEqual(["-r 7" in line for line in shown], [False, True, True, True])
            self.assertIn(f"Clean mode · pastes directly · {sandbox.ROOT.name}", shown[0])

    def test_how_long_each_stays(self):  # DIC-17.3
        stays = {state: notify._KIND[kind][1] for state, (_, _, kind) in notify.NOTICES.items()}
        self.assertEqual({stays[s] for s in ("error", "unavailable")}, {0})  # until closed
        for problem in ("silent", "no-speech", "check", "nothing"):
            self.assertGreater(stays[problem], stays["pasted"])

    def test_which_are_shown(self):  # DIC-17.4
        for level, shown in (("all", ["recording", "pasted", "silent", "error"]),
                             ("results", ["pasted", "silent", "error"]),
                             ("errors", ["silent", "error"]), ("none", [])):
            with self.subTest(level), sandbox.Programs(notify_send="echo 7") as p, \
                    mock.patch.object(notify, "NOTIFY_LEVEL", level):
                for state in ("recording", "pasted", "silent", "error"):
                    notify.Notifier()(state)
                self.assertEqual(len(p.calls("notify-send")), len(shown))

    def test_text_is_shown_as_it_is(self):
        with sandbox.Programs(notify_send="echo 7") as p:
            notify.Notifier()("pasted", "--flag <b> & more")
            self.assertTrue(p.calls("notify-send")[0].endswith("-- Pasted --flag &lt;b&gt; &amp; more"))


class Sound(unittest.TestCase):
    def test_silence_is_not_the_same_as_no_words(self):  # DIC-19.1, DIC-19.2
        for sound, title, says in (((0.0,) * 5, "Microphone is silent", "no audio reaches the microphone"),
                                   ((0.3,) * 5, "No speech heard", "closer to the mic")):
            with self.subTest(title), Service(sound=sound) as s:
                s.say("")
                self.assertEqual((s.titles()[-1], s.pasted()), (title, []))
                self.assertIn(says, s.programs.calls("notify-send")[-1])


class Tray(unittest.TestCase):
    def test_says_the_state(self):  # DIC-18.1
        self.assertIn("not running", tray.headline(None))
        with Service() as s:
            self.assertIn("Ready · Clean mode", tray.headline(s.daemon.status()))
            s.record(mode="structure")
            self.assertRegex(tray.headline(s.daemon.status()), r"Recording \d+ s · Structure mode")
            s.do("cancel")
            for problem, words in (("missing", "there is no API key"), ("refused", "Anthropic refused the API key")):
                s.claude.key = problem  # DIC-18.7
                self.assertEqual(tray.headline(s.daemon.status()), f"Not tidying: {words}")
                config.set_mode("raw")  # which needs no key
                self.assertIn("Ready · Raw mode", tray.headline(s.daemon.status()))
                config.set_mode("clean")
            old = {k: v for k, v in s.daemon.status().items() if k != "key"}  # from a service before this
            self.assertIn("Ready", tray.headline(old))
        tray.write_icons(sandbox.ROOT / "icons")
        icons = {p.name: p.read_text() for p in (sandbox.ROOT / "icons").iterdir()}
        self.assertEqual(len(set(icons.values())), len(tray.COLORS) * len(config.MODES))  # each looks different

    def test_the_menu(self):  # DIC-18.2, DIC-18.3, DIC-18.4, DIC-18.5
        """The real menu, on a screen of its own, with a stand-in service."""
        read, write = os.pipe()
        with subprocess.Popen(["Xvfb", "-displayfd", str(write), "-nolisten", "tcp"], pass_fds=[write],
                              stderr=subprocess.DEVNULL) as screen, os.fdopen(read) as number:
            os.close(write)
            try:
                env = {**os.environ, "DISPLAY": f":{number.readline().strip()}", "GDK_BACKEND": "x11"}
                r = subprocess.run(["dbus-run-session", "--", "/usr/bin/python3",
                                    str(sandbox.REPO / "tests" / "tray_menu.py")], env=env, capture_output=True,
                                   text=True, timeout=30)
            finally:
                screen.terminate()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("menu ok", r.stdout)

    def test_follows_what_a_command_sets(self):  # DIC-18.3
        with Service() as s:
            for command, key, value in ((["mode", "raw"], "mode", "raw"), (["preview", "on"], "preview", True),
                                        (["autostop", "on"], "autostop", True), (["tech", "on"], "tech", True)):
                sandbox.output(cli.main, command)
                self.assertEqual(tray.view(s.daemon.status())["defaults"][key], value)


if __name__ == "__main__":
    unittest.main()
