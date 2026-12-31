"""`dictate key`: how a new key is asked for, checked, and saved, and that it is never shown."""
import os
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import sandbox
from claude_dictation import claude, cli, config, doctor, ipc, key

REFUSED = claude.KEY_TROUBLE["refused"]


class Dialog(unittest.TestCase):
    """The dialogs are a stand-in kdialog that takes its answers from files, one for each call."""

    def setUp(self):
        config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        claude.KEY_FILE.unlink(missing_ok=True)
        self.addCleanup(claude.KEY_FILE.unlink, missing_ok=True)

    def set_key(self, *typed: str, answers: tuple = ("",), sure: bool = False, status=None, **programs) -> tuple:
        """(exit code, all that was shown, the keys that were checked). answers: what check_key says to each."""
        said, checked = iter(answers), []
        texts = Path(sandbox.ROOT / f"typed-{id(typed)}")
        texts.mkdir(exist_ok=True)
        for old in texts.iterdir():
            old.unlink()
        for n, text in enumerate(typed):
            (texts / str(n)).write_text(text + "\n")
        kdialog = (f'case "$3" in --warningyesno) exit {int(not sure)};; --password) for f in "{texts}"/[0-9]; do '
                   '[ -e "$f" ] || exit 1; cat "$f"; mv "$f" "$f-used"; exit 0; done;; esac')
        programs = {"kdialog": kdialog, "notify_send": "echo 7", **programs}

        def check(value: str) -> str:
            checked.append(value)
            return next(said)
        with sandbox.Programs(("mv",), **{k: v for k, v in programs.items() if v is not None}) as p, \
                mock.patch.object(key, "check_key", check), mock.patch.object(ipc, "status", lambda: status), \
                mock.patch.dict("sys.modules", anthropic=SimpleNamespace()):
            code, text = sandbox.output(cli.main, ["key", "--gui"])
            shown = text + "\n".join(p.calls())
        for value in typed:  # whatever happens, it is in nothing that is printed, shown, or given to a program
            if value.strip():
                self.assertNotIn(value.strip(), shown)
        self.assertEqual([x.name for x in config.CONFIG_DIR.glob(".anthropic*")], [])
        return code, shown, checked

    def test_saves_what_anthropic_accepts(self):  # DIC-22.5, DIC-22.6
        code, shown, checked = self.set_key("  sk-new ")
        self.assertEqual((code, checked, claude.KEY_FILE.read_text()), (0, ["sk-new"], "sk-new\n"))
        self.assertEqual(claude.KEY_FILE.stat().st_mode & 0o777, 0o600)
        self.assertIn("Anthropic accepts the key", shown)
        self.assertIn("checked with api.anthropic.com", shown)

    def test_a_refused_key_is_asked_for_again(self):  # DIC-22.6
        claude.KEY_FILE.write_text("sk-old\n")
        code, shown, _ = self.set_key("sk-bad", answers=(REFUSED,))
        self.assertEqual((code, claude.KEY_FILE.read_text()), (1, "sk-old\n"))
        self.assertIn("refused the API key, so it was not saved", shown)
        self.assertEqual(self.set_key("sk-bad", "sk-good", answers=(REFUSED, ""))[0], 0)
        self.assertEqual(claude.KEY_FILE.read_text(), "sk-good\n")

    def test_one_that_cannot_be_checked_needs_a_yes(self):  # DIC-22.7
        claude.KEY_FILE.write_text("sk-old\n")
        for sure, code, left in ((False, 1, "sk-old\n"), (True, 0, "sk-new\n")):
            with self.subTest(sure=sure):
                got, shown, _ = self.set_key("sk-new", answers=("no connection to Anthropic",), sure=sure)
                self.assertEqual((got, claude.KEY_FILE.read_text()), (code, left))
                self.assertIn("could not be checked: no connection to Anthropic. Save it anyway? It replaces", shown)

    def test_what_is_no_key_goes_nowhere(self):  # DIC-22.5
        for typed in ((), ("",), ("   ",), ("sk one",), ("sk-é",), ("sk\x07",)):
            with self.subTest(typed=typed):
                code, _, checked = self.set_key(*typed)
                self.assertEqual((code, checked, claude.KEY_FILE.exists()), (1, [], False))

    def test_one_in_the_settings_file_counts(self):  # DIC-22.8
        with mock.patch.dict(config._FILE, DICTATE_ANTHROPIC_API_KEY="sk-settings"):
            code, shown, checked = self.set_key("sk-new")
        self.assertEqual((code, checked, claude.KEY_FILE.exists()), (1, [], False))
        self.assertIn("that one counts", shown)
        self.assertNotIn("sk-settings", shown)

    def test_a_linked_file_stays_a_link(self):
        real = sandbox.ROOT / "dotfiles-key"
        claude.KEY_FILE.symlink_to(real)
        self.set_key("sk-new")
        self.assertEqual((claude.KEY_FILE.is_symlink(), real.read_text()), (True, "sk-new\n"))

    def test_says_what_went_wrong(self):
        with mock.patch.object(key, "write_in", side_effect=OSError(28, "No space left on device")):
            self.assertIn("The key was not saved: No space left on device.", self.set_key("sk-new")[1])
        self.assertIn("Run in a terminal: dictate key", self.set_key("sk-new", kdialog=None)[1])
        self.assertIn("The dialog could not open", self.set_key("sk-new", kdialog="exit 254")[1])
        self.assertIn("still uses an older key", self.set_key("sk-new", status={"key": "refused"})[1])

    def test_without_the_environment_nobody_types_a_key(self):
        with sandbox.Programs(kdialog="") as p, mock.patch.dict("sys.modules", anthropic=None):
            self.assertEqual(key.run(gui=True), 1)
        self.assertEqual(p.calls("kdialog --title Claude Dictation --password"), [])
        self.assertIn("install.sh", p.calls("kdialog")[0])


class Typed(unittest.TestCase):
    def test_never_as_an_argument(self):  # DIC-22.5
        text = []
        with mock.patch("sys.stderr", SimpleNamespace(write=text.append, flush=lambda: None)), \
                self.assertRaises(SystemExit) as end:
            cli.main(["key", "sk-typed"])
        self.assertEqual(end.exception.code, 2)
        self.assertNotIn("sk-typed", "".join(text))

    def test_only_where_it_stays_hidden(self):  # DIC-22.5
        def shows(_):
            key.warnings.warn("no terminal", key.getpass.GetPassWarning, stacklevel=1)
            raise AssertionError("it was read all the same")
        with mock.patch.object(key.getpass, "getpass", shows), \
                mock.patch.dict("sys.modules", anthropic=SimpleNamespace()):
            code, text = sandbox.output(key.run, False)
        self.assertEqual(code, 1)
        self.assertIn("dictate key --gui", text)

    def test_in_the_terminal(self):  # DIC-22.5
        config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        self.addCleanup(claude.KEY_FILE.unlink, missing_ok=True)
        with mock.patch.object(key.getpass, "getpass", lambda _: "sk-typed"), \
                mock.patch.object(key, "check_key", lambda _: ""), \
                mock.patch.dict("sys.modules", anthropic=SimpleNamespace()):
            code, text = sandbox.output(key.run, False)
        self.assertEqual((code, claude.KEY_FILE.read_text()), (0, "sk-typed\n"))
        self.assertNotIn("sk-typed", text)


class Checked(unittest.TestCase):
    """The free question to Anthropic, with a stand-in for its package."""

    class APIConnectionError(Exception): ...

    class APIStatusError(Exception):
        def __init__(self, status_code: int) -> None:
            super().__init__("sk-1 is not valid")
            self.status_code = status_code

    def test_what_the_answer_means(self):  # DIC-22.6, DIC-22.7, DIC-23.5
        for answer, reason in ((None, ""), (self.APIStatusError(401), REFUSED), (self.APIStatusError(500), "HTTP 500"),
                               (self.APIConnectionError("sk-1"), "no connection")):
            client = mock.MagicMock()
            client.models.retrieve.side_effect = answer
            package = SimpleNamespace(APIConnectionError=self.APIConnectionError, APIStatusError=self.APIStatusError)
            with self.subTest(reason), mock.patch.dict("sys.modules", anthropic=package), \
                    mock.patch.object(claude, "new_client", return_value=client) as made:
                got = claude.check_key("sk-1")
                self.assertEqual((made.call_args.args, client.models.retrieve.call_count), (("sk-1",), 1))
                self.assertIn(reason, got)
                self.assertEqual(got == "", reason == "")
                self.assertNotIn("sk-1", got)

    def test_what_doctor_runs(self):  # DIC-23.5
        for reason, printed in (("", "accepted\n"), (REFUSED, REFUSED + "\n")):
            with mock.patch.object(claude, "check_key", lambda _, reason=reason: reason), \
                    mock.patch("sys.argv", ["-c", str(sandbox.REPO)]):
                self.assertEqual(sandbox.output(exec, doctor._KEY_CHECK, {})[1], printed)


class CurrentKey(unittest.TestCase):
    def test_what_counts_as_a_key(self):  # DIC-22.3, DIC-22.4
        config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        self.addCleanup(claude.KEY_FILE.unlink, missing_ok=True)
        self.addCleanup(claude.KEY_FILE.chmod, 0o600)
        with mock.patch.dict(os.environ, ANTHROPIC_API_KEY="claude-codes-own"):
            for content, value, problem in ((None, "", "missing"), (b"", "", "missing"), (b" \n", "", "missing"),
                                            (b"first\n", "first", ""), (b"second\n", "second", ""),
                                            (b"\xff\xfe", "", "unreadable"), (b"one\ntwo\n", "", "unreadable")):
                with self.subTest(content):
                    claude.KEY_FILE.unlink(missing_ok=True)
                    if content is not None:
                        claude.KEY_FILE.write_bytes(content)
                    now = claude.current_key()
                    self.assertEqual((now.value, now.problem), (value, problem))
                    self.assertNotIn(value or "claude-codes-own", repr(now))
            claude.KEY_FILE.chmod(0)
            self.assertEqual(claude.current_key().problem, "unreadable")

    def test_the_way_to_fix_it(self):  # DIC-12.5
        self.assertIn("from the tray, or with: dictate key", claude.key_trouble("refused"))
        self.assertIn("DICTATE_ANTHROPIC_API_KEY", claude.key_trouble("refused", from_settings=True))


if __name__ == "__main__":
    unittest.main()
