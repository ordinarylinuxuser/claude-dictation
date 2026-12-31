"""The `dictate` command.

  dictate toggle [-m M] [--no-preview] [--tech]  start/stop a dictation (bind to a hotkey)
  dictate start | stop | status
  dictate cancel                             throw the recording away, or stop the one being worked on
  dictate repaste                            paste the last dictation again into the focused window
  dictate mode [clean|structure|raw|next]    default mode for toggle without --mode
  dictate preview [on|off|toggle]            review each dictation before it's pasted
  dictate autostop [on|off|toggle]           end the recording after a pause
  dictate tech [on|off|toggle]               technical wording: plain words become the project's terms
  dictate lexicon [scan|edit|show]           the project's technical lexicon; scan drafts it from the code
  dictate doctor [--mic]                     check the installation (--mic: test the level)
  dictate key [--gui]                        set the Anthropic API key; it is asked for unseen, and checked
  dictate serve | tray                       the background service / the tray icon
  dictate hook                               Claude Code hook: remember the current project
  dictate context [-p DIR]                   show the project context sent to Claude
  dictate clean [TEXT] [-p DIR] [-m MODE]    test the cleanup step on text (or stdin)
  dictate file X.wav [-p DIR] [-m MODE]      test transcription + cleanup on a 16 kHz WAV

Modes: clean (tidy prose), structure (at-a-glance layout), raw (as heard, not sent to Claude).
Technical wording works with clean and structure mode; its terms come from .claude/dictation-lexicon.md.
Settings: DICTATE_* variables in ~/.config/dictate/env (see claude_dictation/config.py).
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from . import config, ipc
from .config import MODES


def _use_venv() -> None:
    """Commands that call Claude or Whisper need the venv; `dictate` itself runs on the system python3."""
    import os
    try:
        import anthropic  # noqa: F401
    except ImportError:
        if config.VENV_PYTHON.exists() and Path(sys.executable) != config.VENV_PYTHON:
            os.execv(config.VENV_PYTHON, [str(config.VENV_PYTHON), "-I", str(config.REPO_DIR / "dictate.py"),
                                          *sys.argv[1:]])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="dictate", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["toggle", "start", "stop", "cancel", "status", "repaste", "mode",
                                        *config.SWITCHES, "lexicon", "doctor", "key", "serve", "tray", "hook",
                                        "context", "clean", "file"])
    ap.add_argument("arg", nargs="?", help="the value for mode/preview/autostop/tech, text for clean, a WAV for file")
    ap.add_argument("-p", "--project", help="project directory (default: last Claude Code project)")
    ap.add_argument("-m", "--mode", default=None, choices=MODES,
                    help="mode for this dictation (default: the one set with `dictate mode`)")
    pv = ap.add_mutually_exclusive_group()
    pv.add_argument("--preview", dest="preview", action="store_true", default=None,
                    help="show the preview for this dictation")
    pv.add_argument("--no-preview", dest="preview", action="store_false", help="paste this dictation directly")
    tg = ap.add_mutually_exclusive_group()
    tg.add_argument("--tech", dest="tech", action="store_true", default=None,
                    help="technical wording for this dictation (or test run)")
    tg.add_argument("--no-tech", dest="tech", action="store_false", help="no technical wording this time")
    ap.add_argument("--mic", action="store_true", help="doctor: also record 2 s and report the level")
    ap.add_argument("--replace", action="store_true",
                    help="lexicon scan: overwrite the existing lexicon (a .bak is kept) instead of writing a draft")
    ap.add_argument("--gui", action="store_true",
                    help="key: ask in a dialog. lexicon scan: report with notifications, open the result")
    a = ap.parse_args(argv)
    if a.project:  # here, as the service would take a relative folder from its own
        folder = Path(a.project).expanduser().resolve()
        if not folder.is_dir():
            ap.error(f"there is no folder {folder}")
        a.project = str(folder)
    if a.command == "file" and not (a.arg and Path(a.arg).is_file()):
        ap.error(f"file takes a WAV; there is no file {a.arg}" if a.arg else "file takes a WAV")
    if a.command == "key" and a.arg:
        ap.error("key takes no value, as it would stay in your shell's history. Run: dictate key. "
                 "If that was a real key, replace it at Anthropic")
    if a.command in ("clean", "file", "key", "serve") or (a.command == "lexicon" and a.arg == "scan"):
        _use_venv()

    if a.command == "hook":
        from .project import record_project_from_hook
        return record_project_from_hook()
    if a.command in ("toggle", "start", "stop", "cancel", "status", "repaste"):
        return ipc.send({"cmd": a.command, "mode": a.mode, "project": a.project, "preview": a.preview,
                         "tech": a.tech})
    if a.command == "mode":
        if a.arg not in (None, *MODES, "next"):
            ap.error("mode takes clean, structure, raw or next")
        m = config.set_mode(a.arg) if a.arg else config.default_mode()
        print(f"Default mode: {m}.")
        if a.arg:
            ipc.notice("setting", f"Default mode: {m}.")
        return 0
    if a.command in config.SWITCHES:
        switch = config.SWITCHES[a.command]
        if a.arg not in (None, "on", "off", "toggle"):
            ap.error("takes on, off or toggle")
        print(msg := switch.set(a.arg) if a.arg else switch.text())
        if a.arg:
            ipc.notice("setting", msg)
        return 0
    if a.command == "lexicon":
        return _lexicon(ap, a)
    if a.command == "doctor":
        from . import doctor
        return doctor.run(a.mic)
    if a.command == "key":
        from . import key
        return key.run(a.gui)
    if a.command == "serve":
        from .daemon import Daemon
        Daemon().serve()
        return 0
    if a.command == "tray":
        from . import tray
        return tray.run()

    from .deliver import plain_text
    from .project import project_context, resolve_project
    project = resolve_project(a.project)
    tech = config.tech_enabled() if a.tech is None else a.tech
    context, terms = project_context(project, tech)
    if a.command == "context":
        print(f"# project: {project}\n# technical wording: {'on' if tech else 'off'}\n"
              f"# whisper hints: {terms}\n\n{plain_text(context)}")
        return 0
    from .cleanup import Cleaner
    if a.command == "file":
        from .transcribe import Transcriber
        t0 = time.monotonic()
        raw = Transcriber()(Path(a.arg), terms)
        print(f"raw ({time.monotonic() - t0:.2f}s incl. model load): {raw}", file=sys.stderr)
    else:
        raw = a.arg if a.arg else sys.stdin.read()
    t0 = time.monotonic()
    cleaned, warning = Cleaner()(raw, context, a.mode or config.default_mode(), tech)
    print(f"cleanup {time.monotonic() - t0:.2f}s" + (f" — warning: {warning}" if warning else ""), file=sys.stderr)
    print(plain_text(cleaned))
    return 0


def _lexicon(ap: argparse.ArgumentParser, a: argparse.Namespace) -> int:
    from .deliver import plain_text
    from .project import NotMade, lexicon_files, lexicon_path, read_lexicon, resolve_project
    from .windows import open_file
    project = resolve_project(a.project)
    action = a.arg or "show"
    if action == "edit":
        try:
            path = lexicon_path(project)
        except NotMade as e:
            print(e, file=sys.stderr)
            return 1
        open_file(path)
        print(path)
        return 0
    if action == "show":
        found = lexicon_files(project)
        if not found:
            print(f"No lexicon for {project or 'this session (no project yet)'}. "
                  "Draft one with: dictate lexicon scan")
        for label, path in found:
            print(f"# {label}: {path}\n{plain_text(read_lexicon(project, label))}")
        return 0
    if action != "scan":
        ap.error("lexicon takes scan, edit or show")
    if not project:
        ap.error("no project: pass -p DIR, or send a prompt in Claude Code first")
    from .lexicon import scan
    from .notify import Notifier
    note = Notifier() if a.gui else (lambda *_: None)
    note("scanning", f"Reading {project.name} and drafting its lexicon (about a minute)…")
    print(f"Scanning {project} …", file=sys.stderr)
    try:
        out, stats = scan(project, a.replace)
    except Exception as e:  # noqa: BLE001 — report any failure the same way
        note("error", f"Lexicon scan failed: {e}")
        print(f"Lexicon scan failed: {e}", file=sys.stderr)
        return 1
    draft = out.name.endswith(".draft.md")
    msg = (f"Draft written next to your lexicon: {out}. Compare and merge what you want." if draft
           else f"Lexicon written: {out}. Review it, then turn on technical wording.")
    if stats.get("cut_off"):
        msg += " The draft was cut off at the end."
    print(f"{msg}\n({stats['model']}, {stats['seconds']} s, {stats['input_tokens']} tokens in, "
          f"{stats['output_tokens']} out)")
    note("scanned", msg)
    if a.gui:
        open_file(out)
    return 0
