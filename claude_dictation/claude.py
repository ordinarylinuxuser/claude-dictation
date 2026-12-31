"""Asking Claude: the key, the client, how much it thinks, and what happens when a model declines."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Any

from .config import API_URL, CLAUDE_MODEL, CONFIG_DIR, env, in_settings_file

# Models that can be re-run on a substitute model by the API if their safety classifier declines.
# Haiku 5.5 has no server-side fallback.
FALLBACK_MODELS = {"claude-sonnet-5-5", "claude-opus-5-5", "claude-opus-5", "claude-fable-5-1", "claude-fable-5-2"}
FALLBACK_BETA = "server-side-fallback-2026-07-01"


KEY_FILE = CONFIG_DIR / "anthropic_key"
KEY_SHAPE = re.compile(r"[!-~]+")  # plain characters with no space: anything else breaks the request that carries it
KEY_TROUBLE = {"missing": "there is no API key", "unreadable": "the API key can't be read",
               "refused": "Anthropic refused the API key"}


@dataclass(frozen=True)
class Key:
    """Your key for dictation. problem: "missing" or "unreadable", or "" when there is one."""
    value: str = field(repr=False)
    from_settings: bool
    problem: str


def current_key() -> Key:
    """The key as it is now. Never Claude Code's own ANTHROPIC_API_KEY, which would bill the wrong account."""
    value, from_settings = env("ANTHROPIC_API_KEY", ""), in_settings_file("ANTHROPIC_API_KEY")
    try:
        value = value or KEY_FILE.read_text().strip()
    except FileNotFoundError:
        pass
    except (OSError, UnicodeDecodeError):
        return Key("", from_settings, "unreadable")
    if not value:
        return Key("", from_settings, "missing")
    return Key(value, from_settings, "") if KEY_SHAPE.fullmatch(value) else Key("", from_settings, "unreadable")


def key_trouble(problem: str, from_settings: bool = False) -> str:
    """What is wrong with the key, a KEY_TROUBLE, and how to set another."""
    fix = ("Change DICTATE_ANTHROPIC_API_KEY in ~/.config/dictate/env, then run: systemctl --user restart dictate"
           if from_settings else "Set one from the tray, or with: dictate key")
    return f"{KEY_TROUBLE[problem]}. {fix}"


def refused(e: Exception) -> bool:
    """Whether Anthropic did not take the key: it is wrong, expired, or deleted."""
    return getattr(e, "status_code", None) == 401


def why(e: Exception, model: str) -> str:
    """Why a request failed, in words. Never the error's own text, which can hold the key."""
    status = getattr(e, "status_code", None)
    known = {401: KEY_TROUBLE["refused"], 402: "your Anthropic account has no credit left",
             403: f"this API key may not use {model}", 404: f"Anthropic has no model called {model}",
             429: "too many requests for now (rate limited)", None: "no connection to Anthropic"}
    return known.get(status, f"Anthropic had a problem (HTTP {status})")


def failure(e: Exception, model: str, key: Key) -> str:
    """What to tell the user when a request with this key failed, and how to fix it when it is the key."""
    return key_trouble("refused", key.from_settings) if refused(e) else why(e, model)


def check_key(key: str) -> str:
    """Asks Anthropic about a key, which costs nothing. "" if it takes it, else why not."""
    import anthropic

    try:
        new_client(key, timeout=5.0).models.retrieve(CLAUDE_MODEL)
    except (anthropic.APIStatusError, anthropic.APIConnectionError) as e:
        return why(e, CLAUDE_MODEL)
    return ""


def reasoning(model: str, effort: str) -> tuple[dict, dict]:
    """(thinking, output_config) for an effort level, where "off" means no reasoning at all."""
    if effort == "off":  # Sonnet 5.5 turns thinking off with between_tools; the others take disabled
        return ({"type": "between_tools"} if model == "claude-sonnet-5-5" else {"type": "disabled"}), {"effort": "low"}
    return {"type": "adaptive"}, {"effort": effort}


def new_client(key: str, timeout: float) -> Any:
    """A client for Anthropic's API. Any: the package is only there in the environment the installer makes."""
    import anthropic

    os.environ.pop("ANTHROPIC_CUSTOM_HEADERS", None)  # it is Claude Code's, and could put another key in place
    direct = anthropic.DefaultHttpxClient(follow_redirects=False)  # what you said goes to API_URL, and nowhere else
    return anthropic.Anthropic(base_url=API_URL, timeout=timeout, max_retries=1, http_client=direct,
                               api_key=key)


def ask(client: Any, request: dict[str, Any], stream: bool = False) -> Any:
    """Sends one request, and returns the whole answer. stream: for one that takes minutes."""
    messages, more = client.messages, {}
    if request["model"] in FALLBACK_MODELS:  # a declined request is re-run on a substitute model, same call
        messages, more = client.beta.messages, {"betas": [FALLBACK_BETA], "fallbacks": "default"}
    if not stream:
        return messages.create(**request, **more)
    with messages.stream(**request, **more) as answer:
        return answer.get_final_message()


def answer_text(answer: Any) -> str:
    """The text of an answer, without the thinking."""
    return "".join(b.text for b in answer.content if b.type == "text").strip()
