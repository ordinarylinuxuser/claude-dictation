"""Talking to the daemon over its Unix socket (one JSON request, one reply)."""
from __future__ import annotations

import json
import socket
import sys

from .config import APP, SOCK
from .notify import Notifier


class Slow(Exception):
    """The service runs, and has not answered in time. What was asked may still happen."""


def request(req: dict, timeout: float = 10) -> str | None:
    """The reply, or None if the service isn't running."""
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            s.connect(str(SOCK))
            s.sendall(json.dumps(req).encode())
            return s.recv(65536).decode()
    except TimeoutError:
        raise Slow from None
    except OSError:
        return None


def status(settings: bool = False) -> dict | None:
    """The service's state, or None if there is no answer."""
    try:
        return json.loads(request({"cmd": "status", "settings": settings}, timeout=2) or "null")
    except (Slow, ValueError):
        return None


def notice(state: str, body: str) -> None:
    """Show a notification through the daemon's bubble when it runs, else directly."""
    try:
        if request({"cmd": "notice", "state": state, "body": body}, timeout=5) is not None:
            return
    except Slow:
        return  # it has the notice, and shows it when it can
    Notifier()(state, body)


def send(req: dict) -> int:
    """For CLI commands: prints the reply. Returns 1 when it did not work, and says why where a shortcut's user sees it."""
    try:
        reply = request(req)
    except Slow:
        reply = "error: the dictation service is slow to answer, and may still do it"
    if reply is None:
        reply = f"The dictation service isn't running. Start it with: systemctl --user start {APP}"
        Notifier()("unavailable", reply)
    elif reply.startswith("error: "):
        Notifier()("error", reply.removeprefix("error: "))
    elif reply != "cannot record":  # the service has already said why
        print(reply)
        return 0
    print(reply, file=sys.stderr)
    return 1
