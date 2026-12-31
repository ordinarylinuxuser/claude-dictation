"""install.sh and uninstall.sh, on a copy of the repo, in a home folder of their own, with stand-in programs."""
import json
import os
import pty
import select
import shutil
import subprocess
import threading
import time
import unittest

import sandbox

TOOLS = ("grep", "cp", "ln", "rm", "mkdir", "chmod", "dirname", "basename", "readlink", "sort", "install", "awk")
PYTHON = """case "$1 $2" in
  "-c import gi"*) exit 0;;
  "-m venv") mkdir -p "$3/bin"
    for p in python pip; do
      printf '#!/bin/sh\\necho "venv-%s $*" >>"%s/calls.log"\\n' "$p" "${0%/*}" >"$3/bin/$p"; chmod +x "$3/bin/$p"
    done;;
  *) exec /usr/bin/python3 "$@";;
esac"""
MINE = {"model": "opus", "note": "é",
        "hooks": {"UserPromptSubmit": [{"matcher": "x", "hooks": [{"type": "command", "command": "my-hook"}]}]}}


class Machine(unittest.TestCase):
    def setUp(self):
        base = sandbox.ROOT / f"m{time.monotonic_ns()}"
        self.repo, self.home = base / "repo", base / "home"
        self.home.mkdir(parents=True)
        self.repo.mkdir()
        for part in ("claude_dictation", "config", "clip", "examples"):
            shutil.copytree(sandbox.REPO / part, self.repo / part, ignore=shutil.ignore_patterns("__pycache__"))
        for part in ("install.sh", "uninstall.sh", "dictate.py", "requirements.lock"):
            shutil.copy(sandbox.REPO / part, self.repo)
        self.settings = self.home / ".claude" / "settings.json"
        self.settings.parent.mkdir()
        self.settings.write_text(json.dumps(MINE))
        self.config, self.state = self.home / ".config/dictate", self.home / ".local/state/dictate"
        self.apps = self.home / ".local/share/applications"
        self.programs = sandbox.Programs(TOOLS, python3=PYTHON, sudo="", systemctl="echo active", kwriteconfig6="",
                                         kbuildsycoca6="", make="", ydotool="", kdialog="", xdg_open="", gcc="",
                                         wayland_scanner="", pkg_config="", pw_record="", wl_copy="", wl_paste="",
                                         notify_send="")
        self.programs.add("sleep")

    def run_script(self, script: str, *args: str, answers: tuple = (), **env: str) -> tuple[int, str]:
        """(exit code, all it printed). answers: (the end of a prompt, the reply), typed at a terminal."""
        keep = {k: v for k, v in os.environ.items() if not k.startswith(("XDG_", "DICTATE_"))}
        env = {**keep, "HOME": str(self.home), "PATH": str(self.programs.dir), **env}
        keyboard, terminal = pty.openpty() if answers else (None, subprocess.DEVNULL)
        with subprocess.Popen([str(self.repo / script), *args], stdin=terminal, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, env=env) as p:
            limit = threading.Timer(20, p.kill)  # a script that waits for ever fails the test, and never hangs it
            limit.start()
            out = b""
            for prompt, reply in answers:
                while not out.endswith(prompt.encode()):
                    byte = p.stdout.read(1)
                    if not byte:
                        raise AssertionError(f"never asked {prompt!r}: {out.decode()}")
                    out += byte
                time.sleep(0.05)  # until the terminal is set for the answer
                os.write(keyboard, reply.encode() + b"\n")
            out += p.stdout.read()
            limit.cancel()
        self.typed = ""  # what the terminal showed of the typing
        while answers and select.select([keyboard], [], [], 0)[0]:
            self.typed += os.read(keyboard, 65536).decode()
        for fd in (keyboard, terminal) if answers else ():
            os.close(fd)
        return p.returncode, out.decode()

    def tree(self) -> dict[str, bytes]:
        return {str(p.relative_to(self.home)): os.readlink(p).encode() if p.is_symlink() else p.read_bytes()
                for p in self.home.rglob("*") if (p.is_symlink() or p.is_file()) and "__pycache__" not in p.parts}


class Install(Machine):
    def test_twice_gives_the_same_and_keeps_what_is_mine(self):  # DIC-21.1, DIC-21.7
        code, text = self.run_script("install.sh")
        self.assertEqual(code, 0, text)
        self.assertIn("==> Checking the installation", text)
        self.assertIn("] pw-record installed", text)
        self.assertEqual(os.readlink(self.home / ".local/bin/dictate"), str(self.repo / "dictate.py"))
        unit = (self.home / ".config/systemd/user/dictate.service").read_text()
        self.assertIn(f"-I {self.repo}/dictate.py serve", unit)
        (self.config / "env").write_text("DICTATE_NOTIFY=errors\n")
        (self.config / "anthropic_key").write_text("key")
        before = self.tree()
        self.assertEqual(self.run_script("install.sh")[0], 0)
        self.assertEqual(self.tree(), before)

    def test_only_the_locked_packages(self):  # the threat model's SEC-SUPPLY
        self.run_script("install.sh")
        self.assertEqual(self.programs.calls("venv-pip"), ["venv-pip install --quiet --disable-pip-version-check "
                                                           "--require-hashes --only-binary=:all: "
                                                           f"-r {self.repo}/requirements.lock"])

    def test_packages_only_on_a_yes(self):  # DIC-21.2
        (self.programs.dir / "kdialog").unlink()
        for answers, code, asked in (((), 1, 0), ((("[y/N] ", "n"),), 1, 0),
                                     ((("[y/N] ", "y"), ("Press Enter to skip it.\n", "")), 0, 1)):
            with self.subTest(answers=answers):
                got, text = self.run_script("install.sh", answers=answers)
                times = len(self.programs.calls("sudo pacman -S --needed kdialog"))
                self.assertEqual((got, times), (code, asked), text)
                self.assertIn("Missing packages: kdialog", text)

    def test_claude_codes_settings(self):  # DIC-21.3
        self.settings.chmod(0o600)
        self.run_script("install.sh")
        self.assertEqual(json.loads(self.settings.with_name("settings.json.bak-dictate").read_text()), MINE)
        now = json.loads(self.settings.read_text())
        self.assertEqual(len(now["hooks"].pop("SessionStart")), 1)
        self.assertIn("dictate hook", now["hooks"]["UserPromptSubmit"].pop()["hooks"][0]["command"])
        self.assertEqual(now, MINE)
        self.assertIn("é", self.settings.read_text())
        self.assertEqual(self.settings.stat().st_mode & 0o777, 0o600)

    def test_settings_that_cannot_be_read_are_left(self):  # DIC-21.3
        self.settings.write_text("{ // mine\n")
        code, text = self.run_script("install.sh")
        self.assertEqual((code, self.settings.read_text()), (0, "{ // mine\n"))
        self.assertIn("is not valid JSON", text)

    def test_shortcuts(self):  # DIC-21.4
        rc = self.home / ".config/kglobalshortcutsrc"
        rc.parent.mkdir(exist_ok=True)
        rc.write_text("[kwin]\nOne=Meta+Alt+S,none,One\nTwo=Meta+F1\\tMeta+Alt+X,none,Two\nOld=none,Meta+Alt+M,Three\n")
        text = self.run_script("install.sh", DICTATE_KEY_TOGGLE="Meta+Num+Ins", DICTATE_KEY_TECH="none")[1]
        for taken in ("Meta+Alt+S", "Meta+Alt+X"):
            self.assertIn(f"Skipping {taken} ", text)
        made = {c.split("--group ")[2].split()[0]: c.split()[-1] for c in self.programs.calls("kwriteconfig6")}
        self.assertEqual(made, {"claude-dictation-toggle.desktop": "Meta+Num+Ins",
                                "claude-dictation-mode.desktop": "Meta+Alt+M",
                                "claude-dictation-repaste.desktop": "Meta+Alt+V"})

    def test_parts_left_out(self):  # DIC-21.5
        self.run_script("install.sh", "--no-hooks", "--no-tray", "--no-shortcuts")
        self.assertEqual(json.loads(self.settings.read_text()), MINE)
        self.assertFalse((self.home / ".config/systemd/user/dictate-tray.service").exists())
        self.assertEqual(self.programs.calls("kwriteconfig6"), [])

    def test_make_is_looked_for(self):  # DIC-21.2
        (self.programs.dir / "make").unlink()
        self.assertIn("Missing packages: make", self.run_script("install.sh")[1])

    def test_a_key_in_the_settings_file_counts(self):  # DIC-22.1
        self.run_script("install.sh")
        (self.config / "env").write_text("DICTATE_ANTHROPIC_API_KEY=x\n")
        text = self.run_script("install.sh")[1]
        self.assertIn("already configured", text)
        self.assertNotIn("No API key yet", text)
        (self.config / "env").unlink()
        text = self.run_script("install.sh", DICTATE_ANTHROPIC_API_KEY="only-in-this-shell")[1]
        self.assertIn("No API key yet", text)

    def test_dry_run_changes_nothing(self):  # DIC-21.6
        for script, step in (("install.sh", "would add SessionStart"), ("uninstall.sh", "==> Claude Code hooks")):
            before = self.tree()
            code, text = self.run_script(script, "--dry-run")
            self.assertEqual((code, self.tree(), self.programs.calls("systemctl")), (0, before, []))
            self.assertIn(step, text)

    def test_the_key(self):  # DIC-22.1
        """dictate key asks for it, unseen, and saves it: see test_key.py."""
        asked = f"venv-python -I {self.repo}/dictate.py key"
        for answers, times in (((), 0), ((("Press Enter to skip it.\n", ""),), 1)):  # with no terminal, it is not asked
            code, text = self.run_script("install.sh", answers=answers)
            self.assertEqual((code, self.programs.calls("venv-python").count(asked)), (0, times), text)
            self.assertIn("No API key yet", text)
        (self.config / "anthropic_key").write_text("key")
        self.run_script("install.sh", answers=(("already configured.\n", ""),))
        self.assertEqual(self.programs.calls("venv-python").count(asked), 1)


class Uninstall(Machine):
    def setUp(self):
        super().setUp()
        self.run_script("install.sh")
        (self.config / "anthropic_key").write_text("key")
        self.state.mkdir(parents=True, exist_ok=True)
        (self.state / "history.jsonl").write_text("{}\n")

    def test_takes_away_only_what_was_installed(self):  # DIC-24.1, DIC-24.2, DIC-24.3, DIC-24.5
        own = self.apps / "my-dictate.desktop"
        own.write_text("[Desktop Entry]\nExec=dictate toggle\n")
        code, text = self.run_script("uninstall.sh")
        self.assertEqual(code, 0, text)
        self.assertEqual(sorted(self.tree()), sorted([
            ".claude/settings.json", ".claude/settings.json.bak-dictate", ".claude/settings.json.bak-dictate-uninstall",
            ".config/dictate/anthropic_key", ".config/dictate/env", ".local/share/applications/my-dictate.desktop",
            ".local/state/dictate/history.jsonl"]))
        self.assertEqual(json.loads(self.settings.read_text()), MINE)
        self.assertIn("my-dictate.desktop", text)
        self.assertIn(f"Kept {self.config} (settings, API key) and {self.state} (history)", text)

    def test_says_what_it_could_not_delete(self):  # DIC-24.4
        elsewhere = self.home.parent / "elsewhere"
        self.config.rename(elsewhere)
        self.config.symlink_to(elsewhere)
        code, text = self.run_script("uninstall.sh", "--purge", answers=(("[y/N] ", "y"),))
        self.assertEqual((code, (elsewhere / "anthropic_key").exists(), self.state.exists()), (1, True, False))
        self.assertIn(f"NOT deleted: {self.config}", text)

    def test_names_a_service_that_did_not_stop(self):  # DIC-24.1
        self.programs.add("systemctl", '[ "$2" != disable ]')
        code, text = self.run_script("uninstall.sh")
        self.assertEqual(code, 0, text)
        self.assertIn("dictate.service may still be running", text)

    def test_goes_on_without_make(self):  # DIC-24.1
        self.programs.add("make", "exit 2")
        code, text = self.run_script("uninstall.sh")
        self.assertEqual((code, json.loads(self.settings.read_text())), (0, MINE), text)

    def test_help_is_only_help(self):
        for script in ("install.sh", "uninstall.sh"):
            self.assertNotIn("set -", self.run_script(script, "--help")[1])

    def test_deletes_the_rest_only_on_a_yes(self):  # DIC-24.4
        for answers, left in (((), True), ((("[y/N] ", "n"),), True), ((("[y/N] ", "y"),), False)):
            with self.subTest(answers=answers):
                code, text = self.run_script("uninstall.sh", "--purge", answers=answers)
                self.assertEqual((code, self.config.exists(), self.state.exists()), (0, left, left), text)


if __name__ == "__main__":
    unittest.main()
