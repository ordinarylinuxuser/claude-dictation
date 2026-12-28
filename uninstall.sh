#!/usr/bin/env bash
# Removes what install.sh set up. Keeps your settings, API key and dictation history unless --purge.
#
#   ./uninstall.sh             remove services, command, Python environment, hooks, desktop entries
#   ./uninstall.sh --purge     also delete ~/.config/dictate (API key, settings) and the history
#   ./uninstall.sh --dry-run   show what would happen, change nothing
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA="$HOME/.local/share/dictate"
BIN="$HOME/.local/bin/dictate"
CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}/dictate"
STATE="${XDG_STATE_HOME:-$HOME/.local/state}/dictate"
UNITS="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
SETTINGS="$HOME/.claude/settings.json"

DRY=false PURGE=false
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY=true ;;
    --purge) PURGE=true ;;
    -h|--help) sed -n '2,6p' "$0"; exit 0 ;;
    *) echo "unknown option: $arg (see --help)" >&2; exit 2 ;;
  esac
done

step() { printf '\n\033[1m==> %s\033[0m\n' "$*"; }
note() { printf '    %s\n' "$*"; }
run() { if $DRY; then printf '    would run:'; printf ' %q' "$@"; echo; else "$@"; fi; }
# remove_dir PATH: refuses anything that isn't one of ours under $HOME, and says so
LEFT=false
remove_dir() {
  [[ -e $1 || -L $1 ]] || return 0
  if [[ -z $HOME || $1 != "$HOME"/* || $1 != */dictate || -L $1 || ! -d $1 ]]; then
    note "NOT deleted: $1 is a link, or not in your home folder. Look at it, and delete it yourself."; LEFT=true
    return 0
  fi
  run rm -rf -- "$1"
}

step "Services"
for unit in dictate-tray.service dictate.service; do
  if [[ -e "$UNITS/$unit" ]]; then
    run systemctl --user disable --now "$unit" ||
      note "$unit may still be running. Stop it with: systemctl --user stop $unit"
    run rm -f -- "$UNITS/$unit"
  fi
done
run systemctl --user daemon-reload
note "Leaving ydotool.service running (other tools may use it)."

step "Command and Python environment"
if [[ -L "$BIN" && "$(readlink "$BIN")" == "$REPO/dictate.py" ]]; then run rm -f -- "$BIN"; fi
remove_dir "$DATA"
if [[ -d "$REPO/clip" ]]; then
  run make --no-print-directory -C "$REPO/clip" clean || note "The clipboard helper's build files are still in $REPO/clip."
fi

step "Claude Code hooks"
if [[ -e "$SETTINGS" ]] && grep -q 'dictate hook' "$SETTINGS"; then
  if $DRY; then
    note "would remove the dictate hooks from $SETTINGS (with a backup)"
  else
    cp -p "$SETTINGS" "$SETTINGS.bak-dictate-uninstall"
    if python3 -I - "$SETTINGS" <<'EOF'
import json, os, pathlib, shutil, sys
p = pathlib.Path(sys.argv[1]).resolve()
try:
    s = json.loads(p.read_text())
except ValueError as e:
    sys.exit(f"    {p} is not valid JSON ({e}), so it was left as it is.")
hooks = s.get("hooks", {})
for ev in list(hooks):
    kept = []
    for entry in hooks[ev]:
        others = [h for h in entry.get("hooks", []) if "dictate hook" not in h.get("command", "")]
        if others or not entry.get("hooks"):  # an entry that was never ours stays as it is
            kept.append({**entry, "hooks": others} if entry.get("hooks") else entry)
    if kept:
        hooks[ev] = kept
    else:
        del hooks[ev]
if not hooks:
    s.pop("hooks", None)
new = p.with_name(p.name + ".dictate-new")  # written whole, then swapped in
new.unlink(missing_ok=True)
with open(os.open(new, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:  # it may hold a token
    f.write(json.dumps(s, indent=2, ensure_ascii=False) + "\n")
shutil.copymode(p, new)
os.replace(new, p)
EOF
    then note "Removed. Backup: $SETTINGS.bak-dictate-uninstall"
    else note "Remove the 'dictate hook' lines from it by hand."; fi
  fi
else
  note "None found."
fi

step "Desktop entries and shortcuts"
for f in "$APPS"/claude-dictation*.desktop; do
  [[ -e $f ]] || continue
  id=$(basename "$f")
  run rm -f -- "$f"
  command -v kwriteconfig6 >/dev/null &&
    run kwriteconfig6 --file kglobalshortcutsrc --group services --group "$id" --key _launch --delete
done
# || true: KDE looks again at the next login
command -v kbuildsycoca6 >/dev/null && run kbuildsycoca6 --noincremental >/dev/null 2>&1 || true
# || true: grep fails when it finds none
other=$(grep -l -E '^Exec=dictate( |$)' "$APPS"/*.desktop 2>/dev/null || true)
if [[ -n $other ]]; then
  note "Shortcuts you created yourself still run 'dictate'; remove them in System Settings:"
  for f in $other; do note "  $(basename "$f")"; done
fi

if $PURGE; then
  step "Settings, API key and history"
  if ! $DRY; then
    ans=""
    if [[ -t 0 ]]; then read -rp "    Delete $CONFIG and $STATE permanently? [y/N] " ans || true  # Ctrl+D is a no
    else note "There is no terminal to ask in, so they stay."; fi
    [[ $ans == [yY]* ]] || { note "Kept $CONFIG and $STATE."; PURGE=false; }
  fi
  if $PURGE; then remove_dir "$CONFIG"; remove_dir "$STATE"; fi
else
  note "Kept $CONFIG (settings, API key) and $STATE (history). Use --purge to delete them."
fi

echo
echo "Claude Dictation is uninstalled. The repository itself is untouched."
if $LEFT; then echo "Some folders were NOT deleted; they are named above." >&2; exit 1; fi
