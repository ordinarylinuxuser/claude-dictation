"""The settings file, and `dictate doctor`."""
import os
import subprocess
import sys
import unittest
import wave
from unittest import mock

import sandbox
from claude_dictation import claude, cli, config, doctor, ipc
from claude_dictation.audio import RATE


def fresh(code: str, settings: str = "", **variables: str) -> str:
    """Runs code in a new program, as the service or a command would start, with this settings file."""
    config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    (config.CONFIG_DIR / "env").write_text(settings)
    try:
        r = subprocess.run([sys.executable, "-c", f"from claude_dictation import config; {code}"], cwd=sandbox.REPO,
                           env={**os.environ, **variables}, capture_output=True, text=True, check=True)
        return r.stdout.strip()
    finally:
        (config.CONFIG_DIR / "env").unlink()


class SettingsFile(unittest.TestCase):
    def test_values(self):  # DIC-23.3, DIC-02.1, DIC-05.3
        for line, code, want, why in (
            ("DICTATE_SOURCE=vm_mic", "config.SOURCE", "vm_mic", "a command reads the file"),
            ('DICTATE_SOURCE="vm_mic"', "config.SOURCE", "vm_mic", "quotes, as systemd allows"),
            ("DICTATE_WHISPER_MODEL=large-v3-turbo", "config.WHISPER_MODEL", "large-v3-turbo", "another speech model"),
            ("DICTATE_AUTOSTOP_SECONDS=3   # pause", "config.AUTOSTOP_SECONDS", "3.0", "a note after the value"),
            ("DICTATE_LANGUAGE=   # detect", "repr(config.LANGUAGE)", "''", "an empty value with a note"),
            ("#DICTATE_SOURCE=x", "repr(config.SOURCE)", "''", "a line that is off"),
            ("DICTATE_MAX_SECONDS=abc", "config.MAX_SECONDS, len(config.SETTING_PROBLEMS)", "180 1", "not a number"),
            ("DICTATE_BEAM=nan", "config.WHISPER_BEAM", "1", "not a usable number"),
            ("DICTATE_HISTORY=true", "config.HISTORY, config.SETTING_PROBLEMS", "True []", "another word for on"),
            ("DICTATE_CONFIRM=off", "config.CONFIRM", "False", "another word for off"),
            ("DICTATE_HISTORY=maybe", "config.HISTORY, len(config.SETTING_PROBLEMS)", "True 1", "neither on nor off"),
            ("DICTATE_FOCUS=maybe", "config.FOCUS, len(config.SETTING_PROBLEMS)", "restore 1", "not a choice"),
        ):
            with self.subTest(why):
                self.assertEqual(fresh(f"print({code})", line + "\n"), want)

    def test_where_the_key_may_go(self):  # DIC-22.2
        default = "https://api.anthropic.com"
        for value, used in (("https://proxy.example/v1", None), ("http://localhost:8080", None),
                            ("http://127.0.0.1:1/x", None), ("http://example.com", default), ("example.com", default),
                            ("http://localhost@example.com", default), ("http://localhost.example.com", default)):
            with self.subTest(value):
                got = fresh("print(config.API_URL, len(config.SETTING_PROBLEMS))", f"DICTATE_API_URL={value}\n")
                self.assertEqual(got, f"{used or value} {int(used is not None)}")

    def test_a_variable_for_one_command_wins(self):
        self.assertEqual(fresh("print(config.NOTIFY_LEVEL)", "DICTATE_NOTIFY=errors\n", DICTATE_NOTIFY="none"), "none")

    def test_every_setting_the_installer_offers_can_be_turned_on(self):  # DIC-02.1, DIC-05.3
        script = (sandbox.REPO / "install.sh").read_text()
        offered = [line[1:] for line in script.splitlines() if line.startswith("#DICTATE_") and "=" in line]
        self.assertGreater(len(offered), 5)
        self.assertEqual(fresh("print(config.SETTING_PROBLEMS, config.AUTOSTOP_SECONDS)", "\n".join(offered)), "[] 1.5")


class Switches(unittest.TestCase):
    def test_each_is_kept_and_says_what_it_is(self):  # DIC-02.5, DIC-13.4, DIC-18.3
        with mock.patch.object(cli.ipc, "notice") as notice:
            for name, switch in config.SWITCHES.items():
                self.addCleanup((config.STATE_DIR / name).unlink, missing_ok=True)
                for value, on in (("off", False), ("toggle", True), ("toggle", False), ("on", True)):
                    with self.subTest(name, value=value):
                        said = switch.on_text if on else switch.off_text
                        self.assertEqual(sandbox.output(cli.main, [name, value]), (0, said + "\n"))
                        notice.assert_called_with("setting", said)
                        self.assertEqual((switch.enabled(), config.defaults()[name]), (on, on))
                        self.assertEqual(sandbox.output(cli.main, [name]), (0, said + "\n"))
        self.assertEqual({"mode", *config.SWITCHES}, set(config.defaults()))


class Doctor(unittest.TestCase):
    ALL = dict.fromkeys(("wl_copy", "wl_paste", "notify_send", "kdialog", "ydotool", "kdotool"), "")

    def run_doctor(self, mic=False, status=None, record="", **changes):
        """record: what pw-record does with the file, its last argument."""
        programs = {**self.ALL, "systemctl": "echo active", "pw_record": record, **changes}
        with sandbox.Programs(**{k: v for k, v in programs.items() if v is not None}) as p, \
                mock.patch.object(ipc, "status", lambda settings: status):
            return (*sandbox.output(doctor.run, mic), p)

    def test_says_what_is_wrong_and_how_to_fix_it(self):  # DIC-23.1
        code, text, _ = self.run_doctor(kdialog=None, systemctl="echo inactive")
        self.assertEqual(code, 1)
        for line in ("[ERR] kdialog installed\n        fix: sudo pacman -S --needed kdialog", "[ok ] ydotool installed",
                     "[ERR] service dictate running\n        fix: systemctl --user enable --now dictate",
                     "[ERR] Anthropic API key configured", "[ERR] dictation service answers"):
            self.assertIn(line, text)

    def test_what_is_optional_is_no_problem(self):  # DIC-23.2
        problems = [self.run_doctor(kdotool=tool)[1].splitlines()[-1] for tool in ("", None)]
        self.assertEqual(*problems)
        self.assertIn("[ - ] kdotool installed", self.run_doctor(kdotool=None)[1])

    def test_a_service_with_older_settings_is_named(self):  # DIC-23.3
        now = config.in_use()
        self.assertIn("[ok ] the service uses your current settings", self.run_doctor(status={"settings": now})[1])
        self.assertIn("still uses older settings (SOURCE)",
                      self.run_doctor(status={"settings": {**now, "SOURCE": "old"}})[1])

    def test_no_setting_is_left_out(self):  # DIC-23.3
        for line in ("DICTATE_BEAM=5", "DICTATE_CONFIRM=0", "DICTATE_PROJECT=/x", "DICTATE_WHISPER_THREADS=2"):
            name = line.split("=")[0].removeprefix("DICTATE_")
            self.assertEqual(fresh(f"print(config.in_use()['{name}'])", line + "\n"), line.split("=")[1])
        self.assertNotIn("sk-1", fresh("from claude_dictation import claude; print(claude.current_key(), "
                                       "config.in_use())", "DICTATE_ANTHROPIC_API_KEY=sk-1\n"))

    def test_runs_no_code_from_the_folder_it_is_used_in(self):
        folder = sandbox.ROOT / "hostile"
        folder.mkdir(exist_ok=True)
        (folder / "anthropic.py").write_text(f"open({str(folder / 'ran')!r}, 'w')")
        python = config.VENV_PYTHON
        python.parent.mkdir(parents=True, exist_ok=True)
        python.symlink_to(sys.executable)
        self.addCleanup(python.unlink)
        before = os.getcwd()
        self.addCleanup(os.chdir, before)
        os.chdir(folder)
        self.run_doctor()
        self.assertFalse((folder / "ran").exists())

    def test_never_shows_the_key_and_names_a_file_others_can_read(self):  # DIC-23.4, DIC-22.2
        key = config.CONFIG_DIR / "anthropic_key"
        config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        key.write_text("sk-very-secret")
        self.addCleanup(key.unlink)
        for mode, mark in ((0o600, "[ok ]"), (0o644, "[ERR]")):
            key.chmod(mode)
            text = self.run_doctor()[1]
            self.assertIn(f"{mark} only you can read the API key file", text)
            self.assertNotIn("sk-very-secret", text)
            self.assertEqual(key.stat().st_mode & 0o777, mode)  # it changes nothing

    def test_asks_whether_the_key_still_works(self):  # DIC-23.5
        config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        claude.KEY_FILE.write_text("sk-very-secret")
        claude.KEY_FILE.chmod(0o600)
        self.addCleanup(claude.KEY_FILE.unlink)
        python = config.VENV_PYTHON
        python.parent.mkdir(parents=True, exist_ok=True)
        self.addCleanup(python.unlink)
        for says, line in (("accepted", "[ok ] Anthropic accepts the API key"),
                           (claude.KEY_TROUBLE["refused"], "(Anthropic refused the API key)\n        fix: " +
                            claude.key_trouble("refused")),
                           ("no connection to Anthropic", "[ERR] Anthropic accepts the API key (no connection"),
                           ("", "[ERR] Anthropic accepts the API key (could not be checked)")):
            with self.subTest(says):
                python.write_text(f"#!/bin/sh\necho '{says}'\n")
                python.chmod(0o755)
                text = self.run_doctor(status={"key": "refused"})[1]
                self.assertIn(line, text)
                self.assertNotIn("sk-very-secret", text)
                self.assertEqual("the service uses that key" in text, says == "accepted")

    def test_microphone_level(self):  # DIC-19.3
        for level, want in ((0, "pure silence"), (100, "very quiet"), (9000, "[ok ] microphone level")):
            with self.subTest(want):
                wav = sandbox.ROOT / f"level-{level}.wav"
                with wave.open(str(wav), "wb") as w:
                    w.setparams((1, 2, RATE, 0, "NONE", ""))
                    w.writeframes(level.to_bytes(2, "little") * RATE)
                with mock.patch("claude_dictation.audio.SOURCE", "vm_mic"):
                    _, text, programs = self.run_doctor(mic=True, record=f'cat "{wav}" >"${{@: -1}}"')
                self.assertIn(want, text)
                self.assertIn("--target vm_mic", programs.calls("pw-record")[0])


if __name__ == "__main__":
    unittest.main()
