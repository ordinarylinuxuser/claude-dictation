"""Run by test_desktop.py under its own X server: builds the real menu, clicks each item, and checks what happens."""
import time

import sandbox  # noqa: F401  (first: it keeps this away from your settings)
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("AyatanaAppIndicator3", "0.1")
from gi.repository import AyatanaAppIndicator3, Gtk  # noqa: E402

from claude_dictation import config, ipc, tray  # noqa: E402

asked, opened, ran = [], [], []
ipc.request = lambda req, timeout=0: asked.append(req["cmd"]) or "ok"
tray.open_file = opened.append
tray.subprocess.run = lambda cmd, **_: ran.append(cmd)
tray.subprocess.Popen = lambda cmd, **_: ran.append(cmd)


def expect(what, want) -> None:
    end = time.monotonic() + 3
    while what() != want:
        assert time.monotonic() < end, f"{what()!r}, not {want!r}"
        time.sleep(0.01)


def status(state: str, key: str = "", **defaults) -> dict:
    defaults = {"mode": "clean", "preview": True, "autostop": True, "tech": False, **defaults}
    return {"state": state, "stage_text": "", "pending": 0, "project": "", "lexicon": True, "can_scan": True,
            "can_cancel": state != "idle", "key": key,
            "seconds": 3, "defaults": defaults, **defaults}


t = tray.Tray(Gtk, AyatanaAppIndicator3)
items = t.items
assert t.indicator.get_secondary_activate_target() is items["toggle"]  # a middle click

# What it shows never counts as a click, whatever it was before.
for st in (status("idle"), status("recording", mode="raw", preview=False, tech=True), None, status("idle")):
    t.refresh(st)
time.sleep(0.05)
assert (asked, config.default_mode()) == ([], "clean"), asked
assert items["mode-clean"].get_active() and not items["cancel"].get_sensitive() and items["repaste"].get_sensitive()
t.refresh(status("recording"))
assert items["toggle"].get_label() == "Stop and paste" and items["cancel"].get_sensitive()
t.refresh(None)
assert not items["toggle"].get_sensitive() and "not running" in items["headline"].get_label()
t.refresh(status("idle"))

t.refresh(status("idle", key="refused"))
assert items["key"].get_label() == "Set the Anthropic API key… (refused)"
assert "refused the API key" in items["headline"].get_label()
t.refresh(status("idle"))
assert items["key"].get_label() == "Set the Anthropic API key…"

for key in ("toggle", "cancel", "repaste"):
    asked.clear()
    items[key].set_sensitive(True)
    items[key].activate()
    expect(lambda: asked, [key])

for key, read, want in (("mode-raw", config.default_mode, "raw"), ("preview", config.preview_enabled, False),
                        ("autostop", config.autostop_enabled, False), ("tech", config.tech_enabled, True)):
    items[key].activate()
    expect(read, want)

config.HISTORY_FILE.write_text("{}\n")
for key, name in (("history", "history.jsonl"), ("glossary", "glossary.md"), ("lexicon", "lexicon.md")):
    opened.clear()
    items[key].activate()
    expect(lambda: [p.name for p in opened], [name])

items["restart"].activate()
expect(lambda: ran, [["systemctl", "--user", "restart", "dictate"]])
items["scan"].activate()
expect(lambda: ran[-1][1:], ["lexicon", "scan", "--gui"])
items["key"].activate()
expect(lambda: ran[-1][1:], ["key", "--gui"])

quits = []
Gtk.main_quit = lambda: quits.append(1)
items["quit"].activate()
expect(lambda: quits, [1])
assert "Restart=on-failure" in (sandbox.REPO / "config/dictate-tray.service").read_text()  # so hidden stays hidden
print("menu ok")
