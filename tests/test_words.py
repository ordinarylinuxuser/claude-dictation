"""What Whisper and Claude are given: modes, the glossary, the project, technical wording, and the lexicon scan."""
import io
import json
import os
import subprocess
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import sandbox
from claude_dictation import claude, cleanup, cli, config, daemon, lexicon, project, tray
from claude_dictation.tray import headline
from service import Claude, Service


class Folder(unittest.TestCase):
    """Each test gets a project, "atlas", that Claude Code was last used in."""

    def setUp(self):
        self.root = sandbox.ROOT / f"p{time.monotonic_ns()}" / "atlas"
        (self.root / ".claude").mkdir(parents=True)
        config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        self.hook(self.root)
        for name in ("glossary.md", "lexicon.md"):
            self.addCleanup((config.CONFIG_DIR / name).unlink, missing_ok=True)
        self.addCleanup(config.PROJECT_FILE.unlink, missing_ok=True)

    def hook(self, cwd: Path) -> str:
        """What Claude Code runs with each prompt; returns what it printed."""
        with mock.patch("sys.stdin", io.StringIO(json.dumps({"cwd": str(cwd), "session_id": "s"}))):
            return sandbox.output(cli.main, ["hook"])[1]

    def write(self, rel: str, text: str) -> Path:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path


class Modes(unittest.TestCase):
    def test_raw_is_as_heard_and_asks_nobody(self):  # DIC-07.4
        with mock.patch.object(cleanup.Cleaner, "_get_client", side_effect=AssertionError("asked")):
            self.assertEqual(cleanup.Cleaner()("um add a flag", "context", "raw", True), ("um add a flag", None))

    def test_default_next_and_for_one_dictation(self):  # DIC-07.5
        with Service() as s:
            for step, mode in (("next", "structure"), ("next", "raw"), ("next", "clean"),
                               ("structure", "structure")):
                sandbox.output(cli.main, ["mode", step])
                self.assertEqual(config.default_mode(), mode)
            s.say("one")
            s.say("two", mode="clean")
            self.assertEqual([mode for _, mode, _ in s.claude.asked], ["structure", "clean"])


class Names(Folder):
    def test_a_glossary_counts_from_the_next_dictation(self):  # DIC-08.1, DIC-08.2, DIC-08.3
        (config.CONFIG_DIR / "glossary.md").write_text("- Freeorbit: mine\n")
        heard, contexts = [], []

        class Listening(Claude):
            def __call__(self, raw, context, *rest):
                contexts.append(context)
                return super().__call__(raw, context, *rest)

        with Service(Listening()) as s:
            s.hear = lambda wav, terms: heard.append(terms) or "words"
            s.daemon.transcribe.hear = s.hear
            for names in ("- `orbitd`: the daemon\n", "- `orbitd`: the daemon\n- `kubectl`: heard as cube control\n"):
                self.write(".claude/dictation.md", names)
                self.hook(self.root)
                s.record()
                s.do("stop")
                s.wait()
        self.assertEqual(heard, [["atlas", "orbitd", "Freeorbit"], ["atlas", "orbitd", "kubectl", "Freeorbit"]])
        self.assertIn("cube control", contexts[1])
        self.assertIn("Freeorbit", contexts[0])

    def test_the_file_with_the_names_is_the_glossary(self):  # DIC-08.5
        other = self.write(".dictation-glossary.md", '- `kubectl`: heard as "cube control"\n')
        self.assertEqual(project.glossary_path(), other)
        self.write(".claude/dictation.md", "# Dictation glossary\n")  # one that was made before, with nothing in it
        self.assertEqual(project.glossary_path(), other)
        self.assertEqual(project.project_context(self.root)[1], ["atlas", "kubectl"])
        self.assertIn("kubectl", lexicon.digest(self.root))
        self.write(".claude/dictation.md", "- `orbitd`: x\n")
        self.assertEqual(project.project_context(self.root)[1], ["atlas", "orbitd"])

    def test_a_long_run_of_spaces_costs_nothing(self):  # the hot path from speech to text
        for text, call in (("- " + " " * 5900 + "y" * 60, project.spellings),
                           ("<!--" * 50_000, project.without_comments),
                           ("- " + " " * 5900 + "y" * 60, project.glossary_terms)):
            with self.subTest(call.__name__):
                start = time.monotonic()
                call(text)
                self.assertLess(time.monotonic() - start, 0.5)

    def test_claude_is_not_told_what_a_name_is(self):  # DIC-08.4
        for line, sent in (('- `orbitd`: the main daemon (often heard as "orbit D", "orbited")',
                            '- `orbitd`: often heard as "orbit D", "orbited"'),
                           ("- `validateSession`: auth helper in `src/auth/session.ts`",
                            "- `validateSession`: `src/auth/session.ts`"),
                           ("- FreeOrbit: sibling project, one word, capital F", "- FreeOrbit: one word, capital F"),
                           ('* `pnpm` — heard as "P N P M", never "npm"', '* `pnpm`: heard as "P N P M", never "npm"'),
                           ("1. kubectl - the cluster tool", "1. kubectl"), ("- `a::b`", "- `a::b`"),
                           ("# Names", "# Names")):
            with self.subTest(line):
                self.assertEqual(project.spellings(line), sent)
        self.write(".claude/dictation.md", "- `orbitd`: the main daemon\n")
        context, terms = project.project_context(self.root)
        self.assertNotIn("main daemon", context)
        self.assertEqual(terms, ["atlas", "orbitd"])

    def test_a_comment_or_the_example_adds_no_name(self):  # DIC-08.4
        project.glossary_path()
        project.lexicon_path()
        context, terms = project.project_context(self.root, tech=True)
        self.assertEqual(terms, ["atlas"])
        for example in ("kubectl", "OrderService"):
            self.assertNotIn(example, context)
        self.write(".claude/dictation.md", "<!-- - `sample`: x\n-->\n- `orbitd`: the daemon\n<!-- `more` -->")
        self.assertEqual(project.project_context(self.root)[1], ["atlas", "orbitd"])

    def test_the_file_is_made_when_there_is_none(self):  # DIC-08.5
        path = project.glossary_path()
        self.assertEqual(path, self.root / ".claude" / "dictation.md")
        self.assertIn("# Dictation glossary", path.read_text())
        path.write_text("mine")
        self.assertEqual(project.glossary_path().read_text(), "mine")


class Project(Folder):
    def test_follows_claude_code_and_adds_nothing_to_it(self):  # DIC-09.1, DIC-09.4
        self.assertEqual(self.hook(self.root), "")
        self.assertEqual(project.resolve_project(), self.root)
        config.PROJECT_FILE.write_text(json.dumps({"cwd": str(self.root), "ts": time.time() - 25 * 3600}))
        self.assertIsNone(project.resolve_project())

    def test_another_for_one_dictation(self):  # DIC-09.2
        self.assertEqual(project.resolve_project(str(sandbox.ROOT)), sandbox.ROOT.resolve())

    def test_none_at_all(self):  # DIC-09.3
        config.PROJECT_FILE.unlink()
        (config.CONFIG_DIR / "glossary.md").write_text("- Freeorbit: mine\n")
        context, terms = project.project_context(project.resolve_project())
        self.assertEqual(terms, ["Freeorbit"])
        self.assertNotIn("Project:", context)
        with Service() as s:
            s.say("still works")
            self.assertEqual(s.clipboard.read_text(), "still works")

    def test_context_shows_what_is_sent(self):  # DIC-09.5
        self.write("CLAUDE.md", "Use tabs.")
        self.write(".claude/dictation-lexicon.md", "- the lamp (`lamp.py`)")
        for flag, tech in (("--tech", True), ("--no-tech", False)):
            shown = sandbox.output(cli.main, ["context", flag])[1]
            self.assertIn(project.project_context(self.root, tech)[0], shown)
            self.assertIn("Use tabs.", shown)


class HostileProject(Folder):
    """What a project's author can put in it (the threat model's second attacker)."""

    def test_links_that_lead_out_or_to_a_secret_are_not_sent(self):  # DIC-09.5
        outside = self.root.parent / "outside.md"
        outside.write_text("HIDDEN")
        self.write(".env", "HIDDEN")
        for rel in ("CLAUDE.md", ".claude/dictation.md", ".dictation-glossary.md", ".claude/dictation-lexicon.md"):
            for target in (outside, self.root / ".env"):
                with self.subTest(rel=rel, target=target.name):
                    (self.root / rel).unlink(missing_ok=True)
                    (self.root / rel).symlink_to(target)
                    self.assertNotIn("HIDDEN", str(project.project_context(self.root, tech=True)))
        (self.root / "CLAUDE.md").unlink()
        self.write("AGENTS.md", "Use tabs.")
        (self.root / "CLAUDE.md").symlink_to("AGENTS.md")  # a link inside the project is fine
        self.assertIn("Use tabs.", project.project_context(self.root)[0])

    def test_my_own_glossary_may_be_a_link(self):  # DIC-08.2
        mine = self.root.parent / "dotfiles.md"
        mine.write_text("- Freeorbit: mine\n")
        (config.CONFIG_DIR / "glossary.md").symlink_to(mine)
        self.assertIn("Freeorbit", project.project_context(None)[1])

    def test_a_scan_writes_only_in_the_project(self):  # DIC-11.3
        victim = self.root.parent / "victim"
        victim.write_text("mine")
        self.write(".claude/dictation-lexicon.md", "# Mine\n- words I wrote by hand over the years, and more of them")
        (self.root / ".claude/dictation-lexicon.draft.md").symlink_to(victim)
        with mock.patch.object(lexicon, "draft", return_value=("- new", {"model": "m"})):
            lexicon.scan(self.root)
            self.assertEqual(victim.read_text(), "mine")
            other = self.root.parent / "other"
            (other / "real").mkdir(parents=True)
            (other / ".claude").symlink_to(self.root.parent)
            with self.assertRaises(PermissionError):
                lexicon.scan(other)
        self.assertFalse((self.root.parent / "dictation-lexicon.md").exists())

    def test_a_file_that_cannot_be_read_costs_nothing(self):  # DIC-12.4
        self.write("CLAUDE.md", "x").chmod(0)
        self.write(".claude/dictation.md", "- `orbitd`: x\n").chmod(0)
        (self.root / ".git").mkdir()
        (self.root / ".git" / "HEAD").write_bytes(b"\xff\xfe")
        with Service() as s:
            self.hook(self.root)
            s.say("still here")
            self.assertEqual(s.clipboard.read_text(), "still here")

    def test_files_that_hold_tokens(self):  # DIC-09.5
        for rel in (".git/config", ".npmrc", ".netrc", "id_ed25519"):
            with self.subTest(rel):
                self.write(rel, "HIDDEN")
                (self.root / "CLAUDE.md").unlink(missing_ok=True)
                (self.root / "CLAUDE.md").symlink_to(rel)
                self.assertNotIn("HIDDEN", project.project_context(self.root)[0])

    def test_only_a_branch_or_a_commit_comes_from_git(self):  # DIC-09.5
        elsewhere = self.root.parent / "elsewhere"
        elsewhere.mkdir()
        self.write(".git", f"gitdir: {elsewhere}\n")
        for head, sent in (("ref: refs/heads/fix/é-1\n", "fix/é-1"), ("0123456789ab" + "c" * 28, "0123456789ab"),
                           ("ref: refs/heads/" + "a" * 5000, None), ("my secret notes", None),
                           ("ref: refs/heads/a\nmore", None)):
            with self.subTest(head[:30]):
                (elsewhere / "HEAD").write_text(head)
                self.assertEqual(project.git_branch(self.root), sent)

    def test_only_the_projects_name_is_sent(self):  # DIC-09.5
        self.assertNotIn(str(self.root.parent), project.project_context(self.root)[0])

    def test_a_scan_runs_nothing_the_project_names(self):
        ran = self.root.parent / "ran"
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        hook = self.write("hook.sh", f"#!/bin/sh\ntouch '{ran}'\n")
        hook.chmod(0o755)
        subprocess.run(["git", "-C", str(self.root), "config", "core.fsmonitor", str(hook)], check=True)
        self.assertIn("hook.sh", lexicon.list_files(self.root))
        self.assertFalse(ran.exists())

    def test_nothing_acts_on_the_terminal(self):
        self.write("CLAUDE.md", "a\x1b[2Jb")
        self.write(".claude/dictation-lexicon.md", "a\x1b[2Jb")
        for command in (["context"], ["lexicon", "show"]):
            self.assertNotIn("\x1b", sandbox.output(cli.main, command)[1])


class NamedFolder(Folder):
    def test_a_relative_folder_and_a_typo(self):  # DIC-09.2
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.root)
        with mock.patch.object(cli.ipc, "send", return_value=0) as sent:
            cli.main(["toggle", "-p", "."])
        self.assertEqual(sent.call_args.args[0]["project"], str(self.root))
        with self.assertRaises(SystemExit):
            sandbox.output(cli.main, ["context", "-p", "no-such-folder"])


class TechnicalWording(Folder):
    def test_when_the_lexicon_goes_along(self):  # DIC-10.4, DIC-10.5
        self.write(".claude/dictation-lexicon.md", "- the lamp (`lamp.py`)")
        for default, this_time, mode, sent in (("on", None, "clean", True), ("off", None, "clean", False),
                                               ("off", True, "clean", True), ("on", False, "clean", False),
                                               ("on", True, "raw", False)):
            with self.subTest(default=default, this_time=this_time, mode=mode), Service() as s:
                config.SWITCHES["tech"].set(default)
                self.hook(self.root)
                with mock.patch.object(daemon, "project_context", wraps=project.project_context) as asked:
                    s.say("words", tech=this_time, mode=mode)
                self.assertEqual((asked.call_args.args[1], s.claude.asked[0][2]), (sent, sent))

    def test_says_when_there_is_no_lexicon(self):  # DIC-10.6
        with Service() as s:
            self.hook(self.root)
            s.say("words", tech=True)
            self.assertIn("(no lexicon)", s.programs.calls("notify-send")[0])
            config.SWITCHES["tech"].set("on")
            self.assertIn("(no lexicon)", headline(s.daemon.status()))


class Scan(Folder):
    def scan(self, *args, draft="- the lamp (`lamp.py`)", **stats):
        answer = (draft, {"model": "m", "seconds": 1, "input_tokens": 1, "output_tokens": 1, **stats})
        with mock.patch.object(cli, "_use_venv"), mock.patch.object(lexicon, "draft", side_effect=(
                draft if isinstance(draft, Exception) else [answer])):
            return sandbox.output(cli.main, ["lexicon", "scan", *args])

    def test_writes_it_and_asks_for_a_review(self):  # DIC-11.1
        code, text = self.scan()
        path = self.root / ".claude" / "dictation-lexicon.md"
        self.assertEqual(code, 0)
        self.assertIn("the lamp", path.read_text())
        self.assertIn(f"{path}. Review it", text)

    def test_mine_is_kept_unless_i_ask(self):  # DIC-11.3, DIC-11.4
        mine = self.write(".claude/dictation-lexicon.md", "# Mine\n- my own words, written by hand over the years")
        before = mine.read_text()
        self.assertIn("dictation-lexicon.draft.md", self.scan()[1])
        self.assertEqual(mine.read_text(), before)
        self.scan("--replace")
        self.assertNotEqual(mine.read_text(), before)
        self.assertEqual(mine.with_name("dictation-lexicon.md.bak").read_text(), before)

    def test_an_empty_file_is_no_lexicon(self):  # DIC-11.1
        self.write(".claude/dictation-lexicon.md", "")
        self.assertEqual(self.scan()[0], 0)

    def test_the_backup_is_all_of_it(self):  # DIC-11.4
        mine = self.write(".claude/dictation-lexicon.md", "")
        mine.write_bytes(b"# Mine\n" + b"- word \xe9\n" * 30_000)
        before = mine.read_bytes()
        self.scan("--replace")
        self.assertEqual(mine.with_name("dictation-lexicon.md.bak").read_bytes(), before)

    def test_says_when_it_cannot_be_made(self):
        (self.root / ".claude").rmdir()
        self.root.chmod(0o500)
        self.addCleanup(self.root.chmod, 0o700)
        code, text = sandbox.output(cli.main, ["lexicon", "edit"])
        self.assertEqual(code, 1)
        self.assertIn("Can't make", text)
        with mock.patch.object(tray.ipc, "notice") as notice:
            tray._edit(project.glossary_path)
        self.assertEqual(notice.call_args.args[0], "not-opened")

    def test_without_a_key_it_says_how_to_set_one(self):  # DIC-12.5
        with mock.patch.object(lexicon, "digest", side_effect=AssertionError("read the project")), \
                self.assertRaisesRegex(RuntimeError, "no API key. Set one from the tray"):
            lexicon.draft(self.root)

    def test_a_refused_key_says_how_to_set_another(self):  # DIC-12.5
        class Refused(Exception):
            status_code = 401
        package = SimpleNamespace(APIStatusError=Refused, APIConnectionError=OSError)
        with mock.patch.dict("sys.modules", anthropic=package), mock.patch.object(lexicon, "new_client"), \
                mock.patch.object(lexicon, "current_key", lambda: claude.Key("sk-1", False, "")), \
                mock.patch.object(lexicon, "ask", side_effect=Refused("sk-1")), \
                self.assertRaisesRegex(RuntimeError, "^Anthropic refused the API key. Set one from the tray"):
            lexicon.draft(self.root)

    def test_the_example_does_not_count_as_mine(self):  # DIC-11.1
        path = project.lexicon_path()
        self.assertIn(f"{path}. Review it", self.scan()[1])
        self.assertIn("the lamp", path.read_text())

    def test_says_when_it_was_cut_off_or_failed(self):  # DIC-11.5
        self.assertIn("cut off", self.scan(cut_off=True)[1])
        code, text = self.scan(draft=RuntimeError("no connection"))
        self.assertEqual(code, 1)
        self.assertIn("Lexicon scan failed: no connection", text)

    def test_passwords_in_manifests(self):  # DIC-11.2
        for line in ("DATABASE_URL: postgres://app:HIDDEN@db/app", "<password>HIDDEN</password>",
                     "ENV DB_PASSWORD HIDDEN",
                     "password 'HIDDEN'", "--extra-index-url https://user:HIDDEN@host/", "POSTGRES_PASS=HIDDEN",
                     "api-key: HIDDEN", '"npmToken": "HIDDEN"', "  - API_KEY=HIDDEN", "PRIVATE_KEY = HIDDEN",
                     "STRIPE_KEY=HIDDEN", "ANTHROPIC_KEY: HIDDEN", "AWS_ACCESS_KEY_ID=HIDDEN", "stripeKey: HIDDEN",
                     "password: |\n  HIDDEN\n\n  HIDDEN", "db_password:\n  HIDDEN",
                     'token = """\nHIDDEN\n"""', "tokens = [\n 'HIDDEN',\n ['HIDDEN'],\n 'HIDDEN'\n]",
                     '"auth": {\n "x": {"y": "HIDDEN"},\n "z": "HIDDEN"\n}', "token = '''HIDDEN'''",
                     "x: sk-HIDDEN0123456789abcdef",
                     "x: AKIAHIDDEN0123456789"):
            with self.subTest(line):
                clean = lexicon.without_secrets(f"a: 1\n{line}\nb: 2\nc: 3")
                self.assertNotIn("HIDDEN", clean)
                self.assertEqual((clean[:5], clean[-5:]), ("a: 1\n", "\nc: 3"))
        for line in ("image: postgres:16", '"react": "^19.0"', "see https://example.com/a", "COPY . /app",
                     '"keywords": ["a"]', "monkey: 1", "keyboard: us", "services:\n  db:\n    image: x"):
            self.assertEqual(lexicon.without_secrets(line), line)

    def test_nothing_private_is_in_what_is_sent(self):  # DIC-11.2
        outside = self.root.parent / "outside.md"
        outside.write_text("HIDDEN outside")
        for rel in (".env", ".env.local", "server.key", "cert.pem", "data.sqlite", "my_secret.py", "token.py",
                    "credentials.py", "src/api_token_store.py"):
            self.write(rel, '"""HIDDEN inside"""\n')
        (self.root / "README.md").symlink_to(outside)
        (self.root / "CLAUDE.md").symlink_to(self.root / ".env")
        self.write("docker-compose.yml", "services:\n  db:\n    POSTGRES_PASSWORD: HIDDEN\n    - API_KEY=HIDDEN\n"
                                         "    image: postgres\n")
        self.write("app.py", '"""Runs the lamp."""\n')
        for in_git in (False, True):
            with self.subTest(in_git=in_git):
                if in_git:
                    subprocess.run(["git", "init", "-q", str(self.root)], check=True)
                text = lexicon.digest(self.root)
                self.assertNotIn("HIDDEN", text)
                self.assertIn("Runs the lamp.", text)
                self.assertIn("image: postgres", text)


if __name__ == "__main__":
    unittest.main()
