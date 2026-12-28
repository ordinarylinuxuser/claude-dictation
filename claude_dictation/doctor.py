"""`dictate doctor`: checks what the installer sets up and says how to fix what isn't right."""
from __future__ import annotations

import shutil
import subprocess
import wave

from . import config, ipc, windows
from .audio import peak_level
from .cleanup import api_key
from .clipboard import clip_helper
from .config import (APP, CLAUDE_MODEL, CONFIG_DIR, HOME, NOTIFY_LEVEL, REPO_DIR, RUNTIME, SOURCE, STRUCTURE_EFFORT,
                     STRUCTURE_MODEL, TECH_EFFORT, TECH_MODEL, VENV_PYTHON, autostop_enabled,
                     default_mode, preview_enabled, tech_enabled)
from .project import lexicon_files, resolve_project


def run(mic: bool) -> int:
    problems = 0

    def check(ok: bool, label: str, fix: str = "", optional: bool = False) -> None:
        nonlocal problems
        mark = "ok " if ok else (" - " if optional else "ERR")
        print(f"[{mark}] {label}" + ("" if ok or not fix else f"\n        fix: {fix}"))
        problems += 0 if ok or optional else 1

    for cmd, pkg in (("pw-record", "pipewire"), ("wl-copy", "wl-clipboard"), ("wl-paste", "wl-clipboard"),
                     ("notify-send", "libnotify"), ("kdialog", "kdialog"), ("ydotool", "ydotool")):
        check(bool(shutil.which(cmd)), f"{cmd} installed", f"sudo pacman -S --needed {pkg}")
    check(windows.available(), "kdotool installed (right paste keys, pasting into the right window)",
          "yay -S kdotool", optional=True)
    check(clip_helper() is not None, "rich-paste helper built (clip/wl-copy-multi)", f"make -C {REPO_DIR / 'clip'}")
    ok = VENV_PYTHON.exists() and subprocess.run([str(VENV_PYTHON), "-I", "-c", "import anthropic, faster_whisper"],
                                                 capture_output=True).returncode == 0
    check(ok, "Python environment with anthropic and faster-whisper", str(REPO_DIR / "install.sh"))
    check(api_key() is not None, "Anthropic API key configured",
          f"install -Dm600 /dev/stdin {CONFIG_DIR / 'anthropic_key'}  (paste the key, Enter, Ctrl+D)")
    key_file = CONFIG_DIR / "anthropic_key"
    if key_file.is_file():
        check(not key_file.stat().st_mode & 0o077, "only you can read the API key file", f"chmod 600 {key_file}")
    for problem in config.SETTING_PROBLEMS:
        check(False, problem, f"edit {CONFIG_DIR / 'env'}")
    for unit, optional in ((APP, False), ("dictate-tray", True), ("ydotool", False)):
        active = subprocess.run(["systemctl", "--user", "is-active", unit], capture_output=True,
                                text=True).stdout.strip() == "active"
        check(active, f"service {unit} running", f"systemctl --user enable --now {unit}", optional=optional)
    status = ipc.status(settings=True)
    check(status is not None, "dictation service answers", f"journalctl --user -u {APP}")
    used = (status or {}).get("settings")
    if used is not None:
        old = [name for name, value in config.in_use().items() if used.get(name) != value]
        check(not old, "the service uses your current settings" if not old else
              f"the service still uses older settings ({', '.join(old)})", f"systemctl --user restart {APP}")
    try:
        settings = (HOME / ".claude/settings.json").read_text()
    except OSError:
        settings = ""
    check("dictate hook" in settings, "Claude Code hooks track the current project",
          str(REPO_DIR / "install.sh"), optional=True)
    project = resolve_project()
    check(project is not None, f"current project: {project or 'none yet'}", "send a prompt in Claude Code",
          optional=True)
    lexicons = lexicon_files(project)
    check(bool(lexicons), "technical lexicon: " + (", ".join(str(p) for _, p in lexicons)
          or "none for this project"), "dictate lexicon scan", optional=True)
    print(f"      default mode: {default_mode()} · preview: {'on' if preview_enabled() else 'off'}"
          f" · auto-stop: {'on' if autostop_enabled() else 'off'} · technical wording: "
          f"{'on' if tech_enabled() else 'off'} · notifications: {NOTIFY_LEVEL}")
    def effort(e: str) -> str:
        return "no reasoning" if e == "off" else f"{e} effort"
    print(f"      cleanup: clean mode {CLAUDE_MODEL} · structure mode {STRUCTURE_MODEL} ({effort(STRUCTURE_EFFORT)})"
          f" · technical wording {TECH_MODEL} ({effort(TECH_EFFORT)})")
    if mic:
        wav = config.private_dir(RUNTIME) / "dictate-mic-check.wav"
        cmd = ["pw-record", "--rate", "16000", "--channels", "1", "--format", "s16"] + \
              (["--target", SOURCE] if SOURCE else [])
        print("      recording 2 s from the microphone, say something…", flush=True)
        try:
            subprocess.run(["timeout", "-s", "INT", "2", *cmd, str(wav)], capture_output=True)
            peak = peak_level(wav)
            check(peak > 0.02, f"microphone level (peak {peak:.3f})",
                  "pure silence: no audio reaches this machine (VM: route the viewer's recording stream to "
                  "your mic)" if peak == 0 else "very quiet: raise the input volume")
        except (OSError, wave.Error) as e:
            check(False, "microphone recording", str(e))
        finally:
            wav.unlink(missing_ok=True)
    print("\nAll good." if problems == 0 else f"\n{problems} problem(s) found.")
    return 0 if problems == 0 else 1
