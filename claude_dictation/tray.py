"""KDE tray icon (StatusNotifierItem via AyatanaAppIndicator). Runs with the system python3."""
from __future__ import annotations

import subprocess
import threading
import time
from pathlib import Path

from . import ipc
from .config import (APP, DESKTOP_ID, HISTORY_FILE, MODES, REPO_DIR, RUNTIME, autostop_enabled, default_mode,
                     preview_enabled, private_dir, set_autostop, set_mode, set_preview, set_tech, tech_enabled)
from .notify import describe
from .project import glossary_path, lexicon_path

COLORS = {"off": "#7f8c8d", "idle": "#3d6a99", "recording": "#d63a3a", "processing": "#d98e04"}


def write_icons(folder: Path) -> None:
    """One SVG per state and mode: a coloured disc with the mode's initial; struck through when off."""
    folder.mkdir(parents=True, exist_ok=True)
    for state, color in COLORS.items():
        for mode in MODES:
            strike = '<line x1="4" y1="18" x2="18" y2="4" stroke="#ffffff" stroke-width="2.2"/>' if state == "off" else ""
            ring = ('<circle cx="11" cy="11" r="10" fill="none" stroke="#ffffff" stroke-opacity="0.9" '
                    'stroke-width="1.5" stroke-dasharray="3 2"/>') if state == "processing" else ""
            svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="22" height="22" viewBox="0 0 22 22">'
                   f'<circle cx="11" cy="11" r="10" fill="{color}"/>{ring}'
                   f'<text x="11" y="15.5" font-family="sans-serif" font-size="13" font-weight="700" '
                   f'text-anchor="middle" fill="#ffffff">{mode[0].upper()}</text>{strike}</svg>')
            (folder / f"dictate-{state}-{mode}.svg").write_text(svg)


def _open(path: Path) -> None:
    subprocess.Popen(["xdg-open", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)


def headline(st: dict | None) -> str:
    """What the tray says about the current state (also its tooltip)."""
    if st is None:
        return "Dictation service is not running"
    line = describe(st["mode"], st["preview"], Path(st["project"]) if st["project"] else None,
                    st["state"] == "recording" and st.get("autostop", False), st.get("tech", False),
                    st.get("lexicon", True))
    more = st.get("pending", 0)
    if st["state"] == "recording":
        return f"Recording {st['seconds']} s · {line}" + (f" · {more} earlier in progress" if more else "")
    if st["state"] == "processing":
        return f"Working: {st.get('stage_text') or 'processing'}" + (f" (+{more - 1} queued)" if more > 1 else "")
    return f"Ready · {line}"


def view(st: dict | None) -> dict:
    """What each part of the tray shows for a status. None: the service isn't running."""
    state = "off" if st is None else st["state"]
    defaults = st["defaults"] if st else {"mode": default_mode(), "preview": preview_enabled(),
                                          "autostop": autostop_enabled(), "tech": tech_enabled()}
    return {"headline": headline(st), "icon": f"dictate-{state}-{st['mode'] if st else defaults['mode']}",
            "toggle": "Stop and paste" if state == "recording" else "Start dictation", "running": st is not None,
            "can_cancel": state == "recording", "can_scan": bool(st and st["can_scan"]), "defaults": defaults}


def _background(call, *args) -> None:
    """The menu never waits: whatever asks the service, or opens something, runs beside it."""
    threading.Thread(target=call, args=args, daemon=True).start()


def _ask(cmd: str) -> None:
    try:
        ipc.request({"cmd": cmd})
    except ipc.Slow:
        pass  # the icon shows what became of it


def _set(write, value: str, on_text: str, off_text: str = "") -> None:
    result = write(value)
    ipc.notice("setting", on_text.format(result) if result else off_text)


class Tray:
    """The icon and its menu. GTK is touched from its own thread only."""

    SWITCHES = {  # its key in the status: label, writer, what is said when on, and when off
        "preview": ("Show preview before pasting", set_preview,
                    "Preview on: you review each dictation.", "Preview off: dictations paste directly."),
        "autostop": ("Stop automatically after a pause", set_autostop,
                     "Auto-stop on: recording ends after a pause.", "Auto-stop off: press the hotkey to stop."),
        "tech": ("Technical wording (use the project's terms)", set_tech,
                 "Technical wording on: plain descriptions become the project's terms.",
                 "Technical wording off: your words are kept as you said them."),
    }

    def __init__(self, gtk, indicator_module) -> None:
        self.gtk = gtk
        self.updating = False  # set while refresh() changes the menu, so that doesn't count as a click
        icons = private_dir(RUNTIME) / "dictate-icons"
        write_icons(icons)
        self.items: dict = {}
        self.menu = self._build()
        ind = self.indicator = indicator_module.Indicator.new(DESKTOP_ID, "dictate-off-clean",
                                                              indicator_module.IndicatorCategory.APPLICATION_STATUS)
        ind.set_icon_theme_path(str(icons))
        ind.set_status(indicator_module.IndicatorStatus.ACTIVE)
        ind.set_title("Claude Dictation")
        ind.set_menu(self.menu)
        ind.set_secondary_activate_target(self.items["toggle"])  # middle-click starts or stops

    def _build(self):
        gtk, menu, group = self.gtk, self.gtk.Menu(), None

        def add(key: str, item, signal: str = "", handler=None, *args):
            self.items[key] = item
            if handler:
                item.connect(signal, handler, *args)
            menu.append(item)
            return item

        def button(key: str, label: str, call, *args) -> None:
            add(key, gtk.MenuItem(label=label), "activate", lambda *_: _background(call, *args))

        add("headline", gtk.MenuItem(label="Starting…")).set_sensitive(False)
        menu.append(gtk.SeparatorMenuItem())
        button("toggle", "Start dictation", _ask, "toggle")
        button("cancel", "Cancel recording", _ask, "cancel")
        button("repaste", "Paste last dictation again", _ask, "repaste")
        menu.append(gtk.SeparatorMenuItem())
        for mode in MODES:
            item = gtk.RadioMenuItem.new_with_label_from_widget(group, f"{mode.capitalize()} mode")
            group = group or item
            add(f"mode-{mode}", item, "toggled", self._mode_clicked, mode)
        for key, (label, *_) in self.SWITCHES.items():
            add(key, gtk.CheckMenuItem(label=label), "toggled", self._switch_clicked, key)
        menu.append(gtk.SeparatorMenuItem())
        button("history", "Open dictation history", lambda: HISTORY_FILE.exists() and _open(HISTORY_FILE))
        button("glossary", "Edit project glossary", lambda: _open(glossary_path()))
        button("lexicon", "Edit project lexicon", lambda: _open(lexicon_path()))
        button("scan", "Draft lexicon from the project's code…", lambda: subprocess.Popen(
            [str(REPO_DIR / "dictate.py"), "lexicon", "scan", "--gui"], start_new_session=True,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        button("restart", "Restart dictation service",
               lambda: subprocess.run(["systemctl", "--user", "restart", APP]))
        menu.append(gtk.SeparatorMenuItem())
        add("quit", gtk.MenuItem(label="Hide tray icon"), "activate", lambda *_: gtk.main_quit())
        menu.show_all()
        return menu

    def _mode_clicked(self, item, mode: str) -> None:
        if not self.updating and item.get_active():
            _background(_set, set_mode, mode, "Default mode: {}.")

    def _switch_clicked(self, item, key: str) -> None:
        if not self.updating:
            _, write, on_text, off_text = self.SWITCHES[key]
            _background(_set, write, "on" if item.get_active() else "off", on_text, off_text)

    def refresh(self, st: dict | None) -> bool:
        """Shows a status. Returns False, so GLib runs it once."""
        now, items = view(st), self.items
        self.updating = True
        try:
            items["headline"].set_label(now["headline"])
            items["toggle"].set_label(now["toggle"])
            for key, on in (("toggle", now["running"]), ("repaste", now["running"]), ("cancel", now["can_cancel"]),
                            ("scan", now["can_scan"])):
                items[key].set_sensitive(on)
            items[f"mode-{now['defaults']['mode']}"].set_active(True)
            for key in self.SWITCHES:
                items[key].set_active(now["defaults"][key])
            self.indicator.set_icon_full(now["icon"], now["headline"])
            self.indicator.set_title(f"Claude Dictation: {now['headline']}")
        finally:
            self.updating = False
        return False


def run() -> int:
    """Shows the tray icon until it is hidden."""
    import gi
    gi.require_version("Gtk", "3.0")
    gi.require_version("AyatanaAppIndicator3", "0.1")
    from gi.repository import AyatanaAppIndicator3, GLib, Gtk

    tray = Tray(Gtk, AyatanaAppIndicator3)

    def watch() -> None:  # one request at a time, however long it takes
        while True:
            GLib.idle_add(tray.refresh, ipc.status())
            time.sleep(0.5)

    _background(watch)
    Gtk.main()
    return 0
