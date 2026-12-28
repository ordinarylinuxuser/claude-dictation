"""`dictate lexicon scan`: reads the project and has Claude draft its technical lexicon.

The digest holds what a newcomer would skim to learn a codebase's vocabulary: the file list, the
README and CLAUDE.md, the manifests, and each source file's leading comment and top-level names.
Nothing else is read, so .env files, keys and data files never leave the machine. Nor does a link out of
the project, or the value of a password in a manifest.
"""
from __future__ import annotations

import os
import re
import subprocess
import time
from pathlib import Path

from .config import LEXICON_FILES, SCAN_EFFORT, SCAN_MODEL, SCAN_PROMPT_FILE, log

SKIP_DIRS = {".git", "node_modules", "vendor", "third_party", "dist", "build", "out", "target", ".venv", "venv",
             "env", "__pycache__", ".mypy_cache", ".pytest_cache", ".tox", ".next", ".nuxt", "coverage",
             ".idea", ".vscode", "site-packages", ".cache", ".gradle", "Pods", "DerivedData"}
DOCS = ("README.md", "README.rst", "README.txt", "README", "CLAUDE.md", ".claude/CLAUDE.md", "AGENTS.md",
        "ARCHITECTURE.md", "CONTRIBUTING.md", "docs/README.md", "docs/index.md", "docs/architecture.md")
MANIFESTS = ("package.json", "pyproject.toml", "setup.cfg", "requirements.txt", "Cargo.toml", "go.mod", "Gemfile",
             "composer.json", "pom.xml", "build.gradle", "build.gradle.kts", "Makefile", "justfile",
             "docker-compose.yml", "docker-compose.yaml", "compose.yaml", "Dockerfile", "CMakeLists.txt",
             "meson.build", "mix.exs", "pubspec.yaml", "Package.swift", "deno.json", "turbo.json", "nx.json")
NEVER_READ = re.compile(r"(^|/)(\.env[^/]*|.*\.(pem|key|p12|pfx|crt|sqlite3?|db)|.*(secret|credential|token).*)$", re.I)
# A manifest such as docker-compose.yml may hold a password itself: its value is left out.
_SECRET_VALUE = re.compile(r"(?im)^(.*?(?:passw(?:or)?d|secret|token|api_?key|credential)[\w\"']*\s*[:=]\s*)\S.*$")

_PY = re.compile(r"^(?:async\s+)?def\s+(\w+)|^class\s+(\w+)", re.M)
_JS = re.compile(r"^export\s+(?:default\s+)?(?:async\s+)?(?:function\*?|class|const|let|interface|type|enum)\s+(\w+)"
                 r"|^(?:async\s+)?(?:function|class)\s+(\w+)", re.M)
_GO = re.compile(r"^func\s+(?:\([^)]*\)\s*)?(\w+)|^type\s+(\w+)", re.M)
_RS = re.compile(r"^\s*pub(?:\([^)]*\))?\s+(?:async\s+)?(?:fn|struct|enum|trait|mod|type)\s+(\w+)", re.M)
_JVM = re.compile(r"^\s*(?:(?:public|internal|open|abstract|final|data|sealed|static|partial)\s+)*"
                  r"(?:class|interface|object|enum|struct|record|protocol)\s+(\w+)", re.M)
_RB = re.compile(r"^\s*(?:class|module|def)\s+([\w:.?!]+)", re.M)
_PHP = re.compile(r"^\s*(?:(?:abstract|final)\s+)?(?:class|interface|trait|function)\s+(\w+)", re.M)
_SH = re.compile(r"^(?:function\s+)?([\w-]+)\s*\(\)\s*\{", re.M)
SYMBOLS = {".py": _PY, ".js": _JS, ".jsx": _JS, ".ts": _JS, ".tsx": _JS, ".mjs": _JS, ".cjs": _JS, ".go": _GO,
           ".rs": _RS, ".java": _JVM, ".kt": _JVM, ".kts": _JVM, ".scala": _JVM, ".cs": _JVM, ".swift": _JVM,
           ".rb": _RB, ".php": _PHP, ".sh": _SH, ".bash": _SH}
OUTLINE_ONLY = {".c", ".h", ".cc", ".cpp", ".hpp", ".m", ".vue", ".svelte", ".ex", ".exs", ".lua", ".dart", ".zig"}
_SKIP_COMMENT = re.compile(r"copyright|license|spdx|eslint|prettier|@ts-|use strict|-\*-|^!|generated", re.I)


def list_files(root: Path, limit: int = 4000) -> list[str]:
    """Tracked files (git ls-files honours .gitignore), else a walk that skips the usual build folders."""
    try:
        out = subprocess.run(["git", "-C", str(root), "ls-files", "--cached", "--others", "--exclude-standard"],
                             capture_output=True, text=True, timeout=10)
        if out.returncode == 0 and out.stdout.strip():
            files = [f for f in out.stdout.splitlines() if not set(Path(f).parts) & SKIP_DIRS]
            return sorted(files)[:limit]
    except (OSError, subprocess.SubprocessError):
        pass
    files: list[str] = []
    for d, dirs, names in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS and not x.startswith("."))
        rel = Path(d).relative_to(root)
        files += [str(rel / n) if str(rel) != "." else n for n in sorted(names)]
        if len(files) >= limit:
            break
    return files[:limit]


def _head(root: Path, rel: str, limit: int) -> str:
    """The start of a project file, or nothing for a binary one or a link that leads out of the project."""
    try:
        path = (root / rel).resolve()
        if not path.is_relative_to(root.resolve()) or NEVER_READ.search(str(path.relative_to(root.resolve()))):
            return ""
        with path.open("rb") as f:
            data = f.read(limit + 1)
    except OSError:
        return ""
    if b"\0" in data[:2048]:
        return ""  # binary
    text = data[:limit].decode("utf-8", errors="replace")
    return text + ("\n[... truncated]" if len(data) > limit else "")


def leading_comment(text: str) -> str:
    """The first line of a file's docstring or top comment, which usually says what it is for."""
    m = re.match(r'\s*(?:#![^\n]*\n)?(?:\s*#[^\n]*coding[^\n]*\n)?\s*(?:[rRuU]?("""|\'\'\'))\s*([^\n]+)', text)
    if m:
        return m.group(2).replace(m.group(1), "").strip()[:160]
    for line in text.splitlines()[:25]:
        s = line.strip()
        if not s:
            continue
        c = re.match(r"(?://+|#+|/\*+|\*+|--|;+|<!--)\s*(.*?)\s*(?:\*/|-->)?$", s)
        if not c:
            break  # code before any comment
        body = c.group(1).strip()
        if body and not _SKIP_COMMENT.search(body) and len(body) > 8:
            return body[:160]
    return ""


def outline(root: Path, files: list[str], budget: int) -> str:
    lines: list[str] = []
    used = 0
    for rel in files:
        ext = Path(rel).suffix.lower()
        pattern = SYMBOLS.get(ext)
        if (pattern is None and ext not in OUTLINE_ONLY) or NEVER_READ.search(rel):
            continue
        if re.search(r"\.min\.|_pb2\.py$|\.pb\.go$|\.d\.ts$|(^|/)(migrations|fixtures|testdata)/", rel):
            continue
        text = _head(root, rel, 65536)
        if not text:
            continue
        names: list[str] = []
        if pattern:
            for m in pattern.finditer(text):
                name = next((g for g in m.groups() if g), None)
                if name and not name.startswith("_") and name not in names:
                    names.append(name)
        about = leading_comment(text)
        line = rel + (f" — {about}" if about else "") + (f" [{', '.join(names[:25])}]" if names else "")
        if used + len(line) > budget:
            lines.append(f"[... {len(files)} files in all; outline truncated]")
            break
        lines.append(line)
        used += len(line) + 1
    return "\n".join(lines)


def digest(root: Path, existing: str | None = None) -> str:
    files = list_files(root)
    parts = [f"<project name=\"{root.name}\">"]
    listing = "\n".join(files[:1500]) + (f"\n[... {len(files) - 1500} more]" if len(files) > 1500 else "")
    parts.append(f"<file_list>\n{listing}\n</file_list>")
    present = set(files)
    for rel in DOCS:
        if rel in present or (root / rel).is_file():
            parts.append(f'<document path="{rel}">\n{_head(root, rel, 14000 if "README" in rel else 10000)}\n</document>')
    for rel in [f for f in files if Path(f).name in MANIFESTS and f.count("/") <= 1][:12]:
        parts.append(f'<manifest path="{rel}">\n{_SECRET_VALUE.sub(r"\1[left out]", _head(root, rel, 4000))}\n</manifest>')
    glossary = root / ".claude" / "dictation.md"
    if glossary.is_file():
        parts.append(f"<dictation_glossary>\n{_head(root, ".claude/dictation.md", 6000)}\n</dictation_glossary>")
    used = sum(len(p) for p in parts)
    parts.append(f"<source_outline>\n{outline(root, files, max(20000, 160000 - used))}\n</source_outline>")
    if existing:
        parts.append("<existing_lexicon>\nThe developer wrote or approved these entries: keep them (fix only "
                     f"paths that no longer exist) and add to them.\n{existing}\n</existing_lexicon>")
    parts.append("</project>")
    return "\n\n".join(parts)


def draft(root: Path, existing: str | None = None) -> tuple[str, dict]:
    """Returns (lexicon Markdown, stats)."""
    from .cleanup import FALLBACK_BETA, FALLBACK_MODELS, api_key, reasoning
    import anthropic

    text = digest(root, existing)
    key = api_key()
    client = anthropic.Anthropic(timeout=300.0, max_retries=1, **({"api_key": key} if key else {}))
    thinking, output_config = reasoning(SCAN_MODEL, SCAN_EFFORT)
    request = dict(model=SCAN_MODEL, max_tokens=16000, system=SCAN_PROMPT_FILE.read_text(), thinking=thinking,
                   output_config=output_config, messages=[{"role": "user", "content": text}])
    t0 = time.monotonic()
    if SCAN_MODEL in FALLBACK_MODELS:
        with client.beta.messages.stream(betas=[FALLBACK_BETA], fallbacks="default", **request) as s:
            resp = s.get_final_message()
    else:
        with client.messages.stream(**request) as s:
            resp = s.get_final_message()
    if resp.stop_reason == "refusal":
        raise RuntimeError("the model declined to draft a lexicon for this project")
    out = "".join(b.text for b in resp.content if b.type == "text").strip()
    out = re.sub(r"^```(?:markdown|md)?\n|\n```$", "", out).strip()
    stats = {"model": resp.model, "seconds": round(time.monotonic() - t0, 1), "digest_chars": len(text),
             "input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens,
             "cut_off": resp.stop_reason == "max_tokens"}
    log(f"lexicon draft: {stats}")
    return out, stats


HEADER = ("<!-- Technical lexicon, drafted by `dictate lexicon scan` on {date} ({model}). Used when technical "
          "wording is on (`dictate tech on`): your everyday words become these terms. Review it: fix or delete "
          "anything wrong, add phrases you actually say. `Backticked` names also help Whisper. -->\n\n")


def scan(root: Path, replace: bool = False) -> tuple[Path, dict]:
    """Drafts the lexicon. Writes it in place if there's none yet (or replace), else next to it as a draft."""
    target = root / LEXICON_FILES[0]
    existing = target.read_text() if target.is_file() else None
    if existing and "drafted by `dictate lexicon scan`" not in existing and len(existing.strip()) < 40:
        existing = None  # an empty template
    body, stats = draft(root, existing)
    content = HEADER.format(date=time.strftime("%Y-%m-%d"), model=stats["model"]) + body + "\n"
    out = target
    if existing and not replace:
        out = target.with_name("dictation-lexicon.draft.md")
    elif existing:
        target.with_name("dictation-lexicon.md.bak").write_text(existing)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(content)
    return out, stats
