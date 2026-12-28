"""The clipboard: rich (HTML + Markdown) through clip/wl-copy-multi, plain wl-copy otherwise."""
from __future__ import annotations

import html
import os
import re
import shutil
import subprocess
import time
import uuid

from .config import REPO_DIR, RICH_PASTE, log


def _inline_html(s: str) -> str:
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`\n]+)`", r"<code>\1</code>", s)
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)


_ITEM_RE = re.compile(r"^(\s*)([-*]|\d+[.)])\s+(.*)$")


def md_to_html(md: str) -> str:
    """The small Markdown subset the cleanup produces: paragraphs, (nested) - and 1. lists, **bold**, `code`."""
    out = ['<meta charset="utf-8">']
    for block in re.split(r"\n\s*\n", md.strip()):
        lines = [line for line in block.split("\n") if line.strip()]
        if not lines:
            continue
        if not _ITEM_RE.match(lines[0]):
            out.append("<p>" + "<br>".join(_inline_html(line.strip()) for line in lines) + "</p>")
            continue
        items: list[list] = []
        for line in lines:
            m = _ITEM_RE.match(line)
            if m:
                items.append([len(m.group(1).expandtabs(4)), "ol" if m.group(2)[0].isdigit() else "ul", m.group(3)])
            else:
                items[-1][2] += " " + line.strip()
        stack: list[tuple[int, str]] = []
        for indent, tag, text in items:
            if stack and indent > stack[-1][0]:
                out.append(f"<{tag}>")
                stack.append((indent, tag))
            else:
                while stack and indent < stack[-1][0]:
                    out.append(f"</li></{stack.pop()[1]}>")
                if stack and stack[-1][1] == tag:
                    out.append("</li>")
                else:
                    if stack:
                        out.append(f"</li></{stack.pop()[1]}>")
                    out.append(f"<{tag}>")
                    stack.append((indent, tag))
            out.append(f"<li>{_inline_html(text)}")
        while stack:
            out.append(f"</li></{stack.pop()[1]}>")
    return "".join(out)


def clip_helper() -> str | None:
    """The program that offers several kinds of text at once, if it was built."""
    for p in (REPO_DIR / "clip" / "wl-copy-multi", shutil.which("wl-copy-multi")):
        if p and os.access(p, os.X_OK):
            return str(p)
    return None


def set_clipboard(text: str) -> None:
    """Puts text on the clipboard, as Markdown and as HTML where it can. Raises RuntimeError if it could not."""
    helper = clip_helper() if RICH_PASTE else None
    if helper and _offer(helper, text):
        return
    _wl_copy(text.encode())


def _offer(helper: str, text: str) -> bool:
    """Has the helper offer text, and waits until the desktop shows this very offer."""
    mark = f"application/x-dictate-{uuid.uuid4().hex}"  # the last dictation's offer has text/html too
    plain = text.encode()
    parts = [(mime, plain) for mime in ("text/plain;charset=utf-8", "text/plain", "UTF8_STRING", "STRING", "TEXT")]
    parts += [("text/html", md_to_html(text).encode()), (mark, b"")]
    try:
        proc = subprocess.Popen([helper], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, start_new_session=True)  # keeps serving after we return
        with proc.stdin as pipe:  # type: ignore[union-attr]  # there is one, as we asked for a pipe
            pipe.write(b"".join(mime.encode() + b"\0" + data + b"\0" for mime, data in parts))
    except OSError as e:
        log(f"wl-copy-multi failed: {e}")
        return False
    end = time.monotonic() + 1.5
    while time.monotonic() < end and proc.poll() is None:
        if mark.encode() in (_wl_paste("--list-types", 0.5) or b""):
            return True
        time.sleep(0.02)
    log("wl-copy-multi did not take the clipboard; falling back to wl-copy")
    return False


def _wl_copy(data: bytes) -> None:
    try:
        ok = subprocess.run(["wl-copy"], input=data, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            timeout=5).returncode == 0
    except (OSError, subprocess.SubprocessError):
        ok = False
    if not ok:
        raise RuntimeError("The clipboard could not be set")


def _wl_paste(option: str, timeout: float = 2) -> bytes | None:
    """wl-paste waits on the program that owns the clipboard, so it gets a limit."""
    try:
        r = subprocess.run(["wl-paste", option], capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def get_clipboard() -> bytes | None:
    """The text on the clipboard, to put back later."""
    return _wl_paste("-n")


def restore_clipboard(data: bytes) -> None:
    """Puts back what get_clipboard returned."""
    _wl_copy(data)
