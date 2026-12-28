"""Asking Claude: the key, the client, how much it thinks, and what happens when a model declines."""
from __future__ import annotations

from typing import Any

from .config import API_URL, CONFIG_DIR, env

# Models that can be re-run on a substitute model by the API if their safety classifier declines.
# Haiku 5.5 has no server-side fallback.
FALLBACK_MODELS = {"claude-sonnet-5-5", "claude-opus-5-5", "claude-opus-5", "claude-fable-5-1", "claude-fable-5-2"}
FALLBACK_BETA = "server-side-fallback-2026-07-01"


def api_key() -> str | None:
    """Your key for dictation, or None."""
    # A dictation-only key, kept out of ANTHROPIC_API_KEY so Claude Code keeps using your claude.ai
    # login (an exported ANTHROPIC_API_KEY would take precedence there).
    key = env("ANTHROPIC_API_KEY", "")
    if key:
        return key
    f = CONFIG_DIR / "anthropic_key"
    return f.read_text().strip() if f.is_file() else None


def reasoning(model: str, effort: str) -> tuple[dict, dict]:
    """(thinking, output_config) for an effort level, where "off" means no reasoning at all."""
    if effort == "off":  # Sonnet 5.5 turns thinking off with between_tools; the others take disabled
        return ({"type": "between_tools"} if model == "claude-sonnet-5-5" else {"type": "disabled"}), {"effort": "low"}
    return {"type": "adaptive"}, {"effort": effort}


def new_client(key: str | None, timeout: float) -> Any:
    """A client for Anthropic's API. Any: the package is only there in the environment the installer makes."""
    import anthropic

    direct = anthropic.DefaultHttpxClient(follow_redirects=False)  # what you said goes to API_URL, and nowhere else
    return anthropic.Anthropic(base_url=API_URL, timeout=timeout, max_retries=1, http_client=direct,
                               **({"api_key": key} if key else {}))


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
