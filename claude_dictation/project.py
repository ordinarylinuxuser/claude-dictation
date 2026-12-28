"""Which project you're in, and the context and vocabulary it gives the cleanup and Whisper."""
from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

from .config import CONFIG_DIR, LEXICON_FILES, PROJECT_FILE, PROJECT_MAX_AGE_H, REPO_DIR, STATE_DIR, env, private_dir

# Files that may hold a secret, by name. They are never read, also through a link.
NEVER_READ = re.compile(r"(^|/)(\.env[^/]*|.*\.(pem|key|p12|pfx|crt|sqlite3?|db)|.*(secret|credential|token).*)$", re.I)


def inside(root: Path, rel: str) -> Path | None:
    """The real path of a project's file, or None when a link leads out of the project or to a secret."""
    root, path = root.resolve(), (root / rel).resolve()
    if not path.is_relative_to(root) or NEVER_READ.search(str(path.relative_to(root))):
        return None
    return path


def read_head(root: Path, rel: str, limit: int) -> str:
    """The start of a file in root. Empty if it is missing, binary, unreadable, or not for reading (see inside)."""
    try:
        path = inside(root, rel)
        if not path or not path.is_file():
            return ""
        with path.open("rb") as f:
            data = f.read(limit + 1)
    except OSError:  # context is a help: a file that can't be read must not cost a dictation
        return ""
    if b"\0" in data[:2048]:
        return ""
    return data[:limit].decode("utf-8", errors="replace") + ("\n[... truncated]" if len(data) > limit else "")


def write_in(root: Path, rel: str, text: str) -> Path:
    """Writes a file in root, whole. It replaces a link, and refuses a folder that leads out of root."""
    target = root / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.parent.resolve().is_relative_to(root.resolve()):
        raise PermissionError(f"{target.parent} leads out of the project, so nothing was written there")
    new = target.with_name(f".{target.name}.new")
    new.unlink(missing_ok=True)
    with new.open("x") as f:
        f.write(text)
    return new.replace(target)


def resolve_project(explicit: str | None = None) -> Path | None:
    """--project, then DICTATE_PROJECT, then the project the Claude Code hook last recorded."""
    for cand in (explicit, env("PROJECT", "")):
        if cand:
            return Path(cand).expanduser().resolve()
    try:
        data = json.loads(PROJECT_FILE.read_text())
        p = Path(data["cwd"])
        if p.is_dir() and time.time() - data.get("ts", 0) < PROJECT_MAX_AGE_H * 3600:
            return p
    except (OSError, ValueError, KeyError):
        pass
    return None


def record_project_from_hook() -> int:
    """Claude Code SessionStart / UserPromptSubmit hook. Prints nothing: hook stdout becomes context."""
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        data = {}
    cwd = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
    try:
        private_dir(STATE_DIR)
        tmp = PROJECT_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps({"cwd": cwd, "session_id": data.get("session_id"), "ts": time.time()}))
        tmp.replace(PROJECT_FILE)
    except OSError:
        pass
    return 0


def git_branch(start: Path) -> str | None:
    """The branch checked out there, or the start of its commit."""
    try:
        return _git_branch(start)
    except (OSError, ValueError):
        return None


def _git_branch(start: Path) -> str | None:
    for d in (start, *start.parents):
        g = d / ".git"
        if g.is_file():  # worktree or submodule: "gitdir: <path>"
            m = re.match(r"gitdir:\s*(.+)", g.read_text().strip())
            g = (d / m.group(1)).resolve() if m else g
        if (g / "HEAD").is_file():
            head = (g / "HEAD").read_text().strip()
            return head.removeprefix("ref: refs/heads/") if head.startswith("ref:") else head[:12]
    return None


def without_comments(text: str) -> str:
    """A glossary or lexicon without its <!-- comments -->, which explain the file and hold examples."""
    return re.sub(r"<!--.*?-->", "", text, flags=re.S).strip()


_TERM_RE = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s*`?([^`:=—–]{1,48}?)`?\s*(?::|=|—|–|\s-\s|$)")


def glossary_terms(text: str) -> list[str]:
    """Backticked words, and the term at the start of each "- term: note" line."""
    terms = re.findall(r"`([^`\n]{1,48})`", text)
    for line in text.splitlines():
        m = _TERM_RE.match(line)
        if m:
            terms.append(m.group(1).strip())
    return terms


_ENTRY = re.compile(r"^(\s*(?:[-*•]|\d+[.)])\s*(?:`[^`]+`|[^`:=—–]{1,48}?))\s*(?::|=|—|–|\s-\s)\s*(.+)$")
_SPELLING = re.compile(r"[\"“”]|\b(?:hear|heard|sounds?|say|said|pronounced?|spelled|spelt|spelling|written|words?"
                       r"|letters?|capitals?|(?:upper|lower) ?case|never|not)\b", re.I)


def spellings(glossary: str) -> str:
    """The glossary as Claude gets it: each name with how it sounds or is written, and not with what it is.

    Told that a name is "the main daemon", Claude put it in where someone said "the main service"."""
    lines = []
    for line in glossary.splitlines():
        if m := _ENTRY.match(line):
            parts = [part.strip() for part in re.split(r"[;,()]", m.group(2))]
            kept = [part if _SPELLING.search(part) else " ".join(re.findall(r"`[^`]+`", part)) for part in parts]
            line = m.group(1) + (": " if any(kept) else "") + ", ".join(filter(None, kept))
        lines.append(line)
    return "\n".join(lines)


def lexicon_files(project: Path | None) -> list[tuple[str, Path]]:
    """(source label, path) of the lexicons that exist: the project's, then your personal one."""
    found = []
    if project and project.is_dir():
        for rel in LEXICON_FILES:
            if (project / rel).is_file():
                found.append((rel, project / rel))
                break
    if (CONFIG_DIR / "lexicon.md").is_file():
        found.append(("personal", CONFIG_DIR / "lexicon.md"))
    return found


def _personal(name: str, limit: int) -> str:
    """Your own file. Unlike a project's, it may be a link to anywhere, such as your dotfiles."""
    path = (CONFIG_DIR / name).resolve()
    return read_head(path.parent, path.name, limit)


def project_context(project: Path | None, tech: bool = False) -> tuple[str, list[str]]:
    """Returns (context block for the cleanup, vocabulary hints for Whisper).

    With tech, the lexicons go in too: they map plain words to the project's technical terms."""
    parts: list[str] = []
    terms: list[str] = []
    if project and project.is_dir():
        branch = git_branch(project)
        parts.append(f"Project: {project.name}" + (f"\nGit branch: {branch}" if branch else ""))
        terms.append(project.name)
        for rel in (".claude/dictation.md", ".dictation-glossary.md"):
            g = without_comments(read_head(project, rel, 6000))
            if g:
                parts.append(f'<glossary source="{rel}">\n{spellings(g)}\n</glossary>')
                terms += glossary_terms(g)
                break
        for rel in ("CLAUDE.md", ".claude/CLAUDE.md"):
            text = read_head(project, rel, 8000)
            if text:
                parts.append(f"<claude_md>\n{text}\n</claude_md>")
                break
        try:
            names = sorted(p.name for p in project.iterdir() if not p.name.startswith("."))[:80]
            if names:
                parts.append("Top-level files: " + ", ".join(names))
        except OSError:
            pass
    g = without_comments(_personal("glossary.md", 4000))
    if g:
        parts.append(f'<glossary source="personal">\n{spellings(g)}\n</glossary>')
        terms += glossary_terms(g)
    if tech:
        for label, _ in lexicon_files(project):
            lx = without_comments(read_head(project, label, 12000) if project and label != "personal" else
                                  _personal("lexicon.md", 12000))
            if not lx:
                continue
            parts.append(f'<lexicon source="{label}">\n{lx}\n</lexicon>')
            terms += re.findall(r"`([^`\n]{1,48})`", lx)  # only code names: the rest are plain phrases
    once: dict[str, str] = {}
    for term in filter(None, terms):
        once.setdefault(term.lower(), term)
    return "\n\n".join(parts), list(once.values())


def _ensure(root: Path, rel: str, template: str, fallback: str) -> Path:
    """The path of a glossary or lexicon, made from its template if there is none."""
    if not (root / rel).exists():
        t = REPO_DIR / "examples" / template
        return write_in(root, rel, t.read_text() if t.is_file() else fallback)
    return root / rel


def glossary_path() -> Path:
    """The current project's glossary (created from the template if missing), else the personal one."""
    project = resolve_project()
    root, rel = (project, ".claude/dictation.md") if project else (CONFIG_DIR, "glossary.md")
    return _ensure(root, rel, "dictation.md", "# Dictation glossary\n\n")


def lexicon_path(project: Path | None = None) -> Path:
    """The project's lexicon (created from the template if missing), else the personal one."""
    project = project or resolve_project()
    root, rel = (project, LEXICON_FILES[0]) if project else (CONFIG_DIR, "lexicon.md")
    return _ensure(root, rel, "dictation-lexicon.md", "# Technical lexicon\n\n")
