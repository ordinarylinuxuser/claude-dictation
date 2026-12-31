"""What was said is never lost, or pasted when it should not be: fallbacks, the preview, paste again, the history."""
import json
import time
import unittest
from types import SimpleNamespace
from unittest import mock

import sandbox
from claude_dictation import claude, cleanup, config, daemon, history
from service import Claude, Service, until

SAID = "um add a flag"


def rows() -> list[dict]:
    return [json.loads(line) for line in history.HISTORY_FILE.read_text().splitlines()]


def editor(edit: str = "cat", code: int = 0) -> dict:
    """A stand-in kdialog. edit: what turns the shown text, "${@: -1}", into the answer."""
    return {"kdialog": f'printf "%s" "${{@: -1}}" | {edit}; exit {code}'}


class Fallback(unittest.TestCase):
    """The real Cleaner, with a stand-in for the anthropic package."""

    class APIConnectionError(Exception): ...

    class APIStatusError(Exception):
        def __init__(self, status_code: int) -> None:
            super().__init__("sk-1 is not valid")
            self.status_code = status_code

    def setUp(self):
        config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        claude.KEY_FILE.write_text("sk-1\n")
        self.addCleanup(claude.KEY_FILE.unlink, missing_ok=True)
        self.cleaner = cleanup.Cleaner()

    def clean(self, result, mode="clean"):
        self.result = result  # not bound to the client, which the Cleaner keeps

        def answer(**_):
            if isinstance(self.result, Exception):
                raise self.result
            text, stop = self.result
            usage = SimpleNamespace(input_tokens=1, output_tokens=1, cache_read_input_tokens=0,
                                    cache_creation_input_tokens=0)
            return SimpleNamespace(model="m", usage=usage, stop_reason=stop,
                                   content=[SimpleNamespace(type="text", text=text)])
        create = SimpleNamespace(create=answer)
        client = SimpleNamespace(messages=create, beta=SimpleNamespace(messages=create))
        client.with_options = lambda **_: client
        client.models = SimpleNamespace(retrieve=lambda _: answer())
        package = SimpleNamespace(Anthropic=lambda **_: client, DefaultHttpxClient=lambda **_: None,
                                  APIConnectionError=self.APIConnectionError, APIStatusError=self.APIStatusError)
        with mock.patch.dict("sys.modules", anthropic=package):
            if mode == "warm":
                with mock.patch.object(cleanup, "log", self.log.append):
                    self.cleaner.warm()
                    until(lambda: self.log)
                return None
            return sandbox.output(self.cleaner, SAID, "", mode)[0]

    def test_words_as_heard_with_the_reason(self):  # DIC-12.1
        for result, mode, reason in (
            (self.APIStatusError(401), "clean", "refused the API key. Set one from the tray, or with: dictate key"),
            (self.APIStatusError(402), "clean", "no credit"),
            (self.APIConnectionError(), "clean", "no connection"),
            (self.APIStatusError(429), "clean", "rate limited"),
            (self.APIStatusError(500), "clean", "HTTP 500"),
            (("", "refusal"), "clean", "declined"),
            (("not json", "end_turn"), "structure", "could not be read"),
        ):
            with self.subTest(reason):
                text, warning = self.clean(result, mode)
                self.assertEqual(text, SAID)
                self.assertIn(reason, warning)
                self.assertNotIn("sk-1", warning)

    def test_without_a_key_nobody_is_asked(self):  # DIC-12.1, DIC-12.5, DIC-22.3
        claude.KEY_FILE.unlink()
        with mock.patch.dict("os.environ", ANTHROPIC_API_KEY="claude-codes-own"):
            text, warning = self.clean(AssertionError("asked"))
        self.assertEqual(text, SAID)
        self.assertIn("there is no API key. Set one from the tray, or with: dictate key", warning)

    def test_remembers_which_key_was_refused(self):  # DIC-18.7
        self.log: list[str] = []
        good = ("Add a flag.", "end_turn")
        for mode in ("clean", "warm"):
            with self.subTest(mode):
                self.clean(good)
                self.assertEqual(self.cleaner.key_problem(), "")
                self.clean(self.APIStatusError(401), mode)
                self.assertEqual(self.cleaner.key_problem(), "refused")
                self.clean(self.APIStatusError(500))
                self.assertEqual(self.cleaner.key_problem(), "refused")
                claude.KEY_FILE.write_text("sk-2\n")
                self.assertEqual(self.cleaner.key_problem(), "")
                claude.KEY_FILE.write_text("sk-1\n")
        claude.KEY_FILE.unlink()
        self.assertEqual(self.cleaner.key_problem(), "missing")

    def test_doubtful_results_carry_a_warning(self):  # DIC-12.2, DIC-12.3
        self.assertIn("may have answered", self.clean(("word " * 60, "end_turn"))[1])
        self.assertIn("cut off", self.clean(("Add a", "max_tokens"))[1])
        self.assertIsNone(self.clean(("Add a flag.", "end_turn"))[1])


class Kept(unittest.TestCase):
    def test_a_later_failure_leaves_the_words(self):  # DIC-12.4
        for stand_in, programs, cleaned in ((Claude(ValueError("odd")), {}, None),
                                          (Claude("Add a flag."), {"wl_copy": "exit 1"}, "Add a flag.")):
            with self.subTest(cleaned), Service(stand_in, programs=programs) as s:
                s.say(SAID)
                self.assertEqual((rows()[0]["raw"], rows()[0]["cleaned"]), (SAID, cleaned))
                self.assertTrue(rows()[0]["error"])
                self.assertIn("is in the history", s.programs.calls("notify-send")[-1])

    def test_words_that_are_not_kept_are_shown_and_not_logged(self):  # DIC-12.4, DIC-20.3
        said: list[str] = []
        with Service() as s, mock.patch.object(history, "HISTORY", False), \
                mock.patch.object(daemon, "log", said.append), \
                mock.patch.object(daemon, "deliver", side_effect=RuntimeError("the clipboard could not be set")):
            s.say("my own words")
            self.assertIn("What you said: my own words", s.programs.calls("notify-send")[-1])
        self.assertIn("the clipboard could not be set", "".join(said))
        self.assertNotIn("my own words", "".join(said))

    def test_a_history_that_cannot_be_written_fails_nothing(self):
        with Service() as s, mock.patch.object(history, "private_dir", side_effect=OSError("disk full")):
            s.say(SAID)
            self.assertEqual(s.titles()[-1], "Pasted")


class Preview(unittest.TestCase):
    def test_shows_all_and_pastes_the_edit(self):  # DIC-13.1, DIC-13.2
        with Service(Claude("Add a flag.", "a warning"), preview="on", programs=editor("sed s/flag/switch/")) as s:
            s.say(SAID)
            shown = "\n".join(s.programs.log.read_text().splitlines())
            for part in ("Add a flag.", SAID, "a warning"):
                self.assertIn(part, shown)
            self.assertEqual(s.clipboard.read_text(), "Add a switch.")
            self.assertEqual(s.titles()[-1], "Pasted")

    def test_cancel_pastes_nothing(self):  # DIC-13.2
        with Service(preview="on", programs=editor(code=1)) as s:
            s.say(SAID)
            self.assertEqual((s.pasted(), rows()[0]["final"], s.titles()[-1]), ([], None, "Cancelled"))

    def test_off_pastes_at_once_and_shows_the_warning(self):  # DIC-13.3
        with Service(Claude("Add a flag.", "a warning")) as s:
            s.say(SAID)
            self.assertEqual((s.programs.calls("kdialog"), len(s.pasted())), ([], 1))
            self.assertIn("Check the result a warning", s.programs.calls("notify-send")[-1])

    def test_for_one_dictation(self):  # DIC-13.4
        for default, this_time, shown in (("on", None, 1), ("on", False, 0), ("off", True, 1)):
            with self.subTest(default=default, this_time=this_time), \
                    Service(preview=default, programs=editor()) as s:
                s.say(SAID, preview=this_time)
                self.assertEqual(len(s.programs.calls("kdialog")), shown)
        (config.STATE_DIR / "preview").unlink()
        self.assertTrue(config.preview_enabled())

    def test_unseen_text_is_never_pasted(self):  # DIC-13.5
        for kdialog in (None, "exit 134"):
            with self.subTest(kdialog=kdialog), Service(preview="on", programs={"kdialog": kdialog}) as s:
                s.say(SAID)
                self.assertEqual((s.pasted(), s.clipboard.read_text()), ([], SAID))
                self.assertIn("No preview", s.programs.calls("notify-send")[-1])

    def test_text_that_looks_like_an_option(self):
        with Service(Claude("--dry-run comes first"), preview="on", programs=editor()) as s:
            s.say(SAID)
            self.assertIn(" -- --dry-run comes first", s.programs.log.read_text())


class OnlyFiller(unittest.TestCase):
    def test_says_there_is_nothing_to_paste(self):  # DIC-06.7
        for preview in ("on", "off"):
            with self.subTest(preview=preview), Service(Claude(""), preview=preview) as s:
                s.say("um uh")
                self.assertEqual((s.titles()[-1], s.pasted(), s.programs.calls("kdialog")),
                                 ("Nothing to paste", [], []))


class PasteAgain(unittest.TestCase):
    def again(self, s: Service, restarted: bool = False) -> str:
        if restarted:
            s.daemon.last_text = None
        before = len(s.titles())
        reply = s.do("repaste")
        until(lambda: len(s.titles()) > before)
        return reply

    def test_the_last_accepted_text(self):  # DIC-16.1, DIC-16.2, DIC-16.3
        for restarted in (False, True):
            with self.subTest(restarted=restarted), Service() as s:
                s.say("keep this")
                with mock.patch.object(daemon, "review", lambda *_: None):
                    s.say("discard this", preview=True)
                s.record()
                s.do("cancel")
                s.window.write_text("win-2")
                s.clipboard.write_text("")
                self.again(s, restarted)
                self.assertEqual(s.clipboard.read_text(), "keep this")
                self.assertEqual((len(s.pasted()), s.window.read_text()), (2, "win-2"))

    def test_says_when_it_fails(self):
        with Service() as s:
            s.say("words")
            s.programs.add("wl-copy", "exit 1")
            self.again(s)
            self.assertEqual(s.titles()[-1], "Dictation failed")

    def test_nothing_yet(self):  # DIC-16.4
        with Service() as s:
            self.assertEqual(self.again(s), "nothing to paste")
            self.assertEqual(s.titles(), ["Nothing to paste"])


class History(unittest.TestCase):
    def test_what_is_kept_and_who_can_read_it(self):  # DIC-20.1, DIC-20.2
        history.STATE_DIR.mkdir(parents=True, exist_ok=True)
        with Service(Claude("Add a flag.")) as s:
            history.HISTORY_FILE.touch(mode=0o644)
            history.STATE_DIR.chmod(0o755)
            s.say(SAID, project=str(sandbox.ROOT))
            row = rows()[0]
            self.assertEqual((row["raw"], row["cleaned"], row["final"], row["mode"], row["project"]),
                             (SAID, "Add a flag.", "Add a flag.", "clean", str(sandbox.ROOT)))
            self.assertRegex(row["ts"], r"^\d{4}-\d\d-\d\dT")
            self.assertEqual(history.HISTORY_FILE.stat().st_mode & 0o777, 0o600)
            self.assertEqual(history.STATE_DIR.stat().st_mode & 0o777, 0o700)

    def test_off_writes_nothing(self):  # DIC-20.3
        with Service() as s, mock.patch.object(history, "HISTORY", False):
            s.say(SAID)
            self.assertFalse(history.HISTORY_FILE.exists())

    def keep(self, *days_ago: float | str, days: float = 90) -> list[str]:
        """Writes a line for each age, or the text itself, clears the old ones, and returns what is left."""
        def line(age) -> str:
            when = time.localtime(time.time() - age * 86400) if isinstance(age, (int, float)) else None
            stamp = "%Y-%m-%dT%H:%M:%S" + ("%z" if when and age < 50 else "")  # older lines have no offset
            return json.dumps({"ts": time.strftime(stamp, when), "raw": str(age)}) if when else age
        history.STATE_DIR.mkdir(parents=True, exist_ok=True)
        history.HISTORY_FILE.write_text("".join(line(age) + "\n" for age in days_ago))
        history.HISTORY_FILE.chmod(0o600)
        with mock.patch.object(history, "HISTORY_DAYS", days):
            sandbox.output(history.forget_old)
        self.assertEqual(history.HISTORY_FILE.stat().st_mode & 0o777, 0o600)
        self.assertEqual([p.name for p in history.STATE_DIR.glob("*history*")], ["history.jsonl"])
        return [json.loads(x)["raw"] if x.startswith("{") else x for x in history.HISTORY_FILE.read_text().splitlines()]

    def test_old_dictations_go(self):  # DIC-20.4
        for given, days, left in (((200, 91, 89, 0), 90, ["89", "0"]), ((200, 91), 90, []), ((89, 0), 90, ["89", "0"]),
                                  ((200, 0), 0, ["200", "0"]), ((8, 6), 7, ["6"]),
                                  ((200, "broken", 1), 90, ["broken", "1"]), (("broken", 200, 1), 90, ["1"]),
                                  (("broken",), 90, ["broken"]), ((), 90, [])):
            with self.subTest(given=given, days=days):
                self.assertEqual(self.keep(*given, days=days), left)

    def test_a_linked_history_stays_a_link(self):  # DIC-20.4
        real = sandbox.ROOT / "elsewhere.jsonl"
        history.HISTORY_FILE.unlink(missing_ok=True)
        history.HISTORY_FILE.symlink_to(real)
        self.addCleanup(history.HISTORY_FILE.unlink)
        self.assertEqual(self.keep(200, 1), ["1"])
        self.assertTrue(history.HISTORY_FILE.is_symlink())

    def test_no_copy_is_left_behind(self):  # DIC-20.4
        copy = history.STATE_DIR / ".history.jsonl.new"
        history.STATE_DIR.mkdir(parents=True, exist_ok=True)
        copy.write_text("from a service that stopped")
        self.assertEqual(self.keep(1, days=0), ["1"])  # which also looks for a copy
        with mock.patch.object(history.shutil, "copyfileobj", side_effect=OSError("disk full")):
            self.assertEqual(self.keep(200, 1), ["200", "1"])

    def test_a_long_history_with_a_broken_line(self):  # DIC-16.2
        with Service(), mock.patch.object(history, "TAIL", 200):
            history.HISTORY_FILE.write_text("x" * 5000 + "\n" + json.dumps({"final": "last"}) + "\n[1]\nnot json\n")
            self.assertEqual(history.last_text(), "last")


if __name__ == "__main__":
    unittest.main()
