"""Claude turns the transcript into the prompt you meant. Structure mode returns JSON we lay out."""
from __future__ import annotations

import json
import threading
from typing import Any

from .claude import answer_text, api_key, ask, new_client, reasoning
from .config import (
    CLAUDE_MODEL,
    CONFIG_DIR,
    PROMPT_FILE,
    STRUCTURE_EFFORT,
    STRUCTURE_MODEL,
    TECH_EFFORT,
    TECH_MODEL,
    log,
)

# Structure mode returns this shape, so the at-a-glance layout is guaranteed by code, not left to the model.
STRUCTURE_SCHEMA = {
    "type": "object",
    "properties": {
        "lead": {"type": "string", "description": "One or two short sentences, at most about 30 words, naming "
                 "what the speaker asks for in general terms. No specifics: file names, steps and details "
                 "belong in points."},
        "steps": {"type": "array", "items": {"type": "string"},
                  "description": "Actions the speaker described in a set order, one per step; otherwise empty."},
        "points": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Two to four words, no full stop."},
                "text": {"type": "string", "description": "One idea in one or two sentences, about 25 words."},
                "details": {"type": "array", "items": {"type": "string"},
                            "description": "Extra specifics for this point as short sub-points; often empty."},
            },
            "required": ["name", "text", "details"],
            "additionalProperties": False,
        }},
        "closing": {"type": "string", "description": "The speaker's own request for feedback or ideas, if they made "
                    "one; otherwise empty. Never invent one."},
    },
    "required": ["lead", "steps", "points", "closing"],
    "additionalProperties": False,
}


def render_structure(data: dict) -> str:
    """Lead, numbered steps, bold-named bullets with sub-bullets, closing; blank lines between blocks."""
    blocks = [data.get("lead", "").strip()]
    steps = [s.strip() for s in data.get("steps", []) if s.strip()]
    if steps:
        blocks.append("\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1)))
    lines = []
    for pt in data.get("points", []):
        name, text = pt.get("name", "").strip().rstrip(".:"), pt.get("text", "").strip()
        if not (name or text):
            continue
        lines.append(f"- **{name}.** {text}" if name else f"- {text}")
        lines += [f"  - {d.strip()}" for d in pt.get("details", []) if d.strip()]
    if lines:
        blocks.append("\n".join(lines))
    blocks.append(data.get("closing", "").strip())
    return "\n\n".join(b for b in blocks if b)


def load_system_prompt() -> str:
    """The prompt that says how to tidy: yours, if you made one."""
    override = CONFIG_DIR / "system-prompt.md"
    return (override if override.is_file() else PROMPT_FILE).read_text()


def pick_model(mode: str, tech: bool) -> tuple[str, str, float]:
    """(model, effort, timeout) for a dictation. The one retry makes the longest wait twice the timeout."""
    if mode == "structure":
        return STRUCTURE_MODEL, STRUCTURE_EFFORT, 30.0
    if tech:
        return TECH_MODEL, TECH_EFFORT, 15.0
    return CLAUDE_MODEL, "off", 10.0  # clean mode: no reasoning, fastest


class Cleaner:
    """Keeps one API client, so its HTTPS connection is reused instead of re-opened per dictation."""

    def __init__(self) -> None:
        self._client = None
        self._key: str | None = None
        self._lock = threading.Lock()
        self.last_model: str | None = None  # the model that actually answered (a fallback included)

    def _get_client(self) -> Any:
        key = api_key()
        with self._lock:
            if self._client is None or key != self._key:  # a changed key file takes effect at once
                self._client = new_client(key, timeout=20.0)
                self._key = key
            return self._client

    def warm(self) -> None:
        """Opens the HTTPS connection before it is needed (a free metadata call, no tokens)."""
        def run() -> None:
            try:
                self._get_client().models.retrieve(CLAUDE_MODEL)
            except Exception as e:  # warming is best effort; the real call reports problems
                log(f"warm-up skipped: {type(e).__name__}")
        threading.Thread(target=run, daemon=True).start()

    def __call__(self, transcript: str, context: str, mode: str = "clean",
                 tech: bool = False) -> tuple[str, str | None]:
        """Returns (text, warning). Falls back to the raw transcript on any API problem.

        tech: also translate plain descriptions into technical terms (see "Technical wording" in the prompt)."""
        self.last_model = None
        transcript = transcript.strip()
        if mode == "raw" or not transcript:
            return transcript, None
        import anthropic

        head = ""
        if context:
            head += f"<project_context>\n{context}\n</project_context>\n\n"
        if mode != "clean":
            head += f"<mode>{mode}</mode>\n\n"
        if tech:
            head += "<technical_wording>on</technical_wording>\n\n"
        # The system prompt and project context repeat from one dictation to the next: cache them.
        user: list[dict] = [{"type": "text", "text": head, "cache_control": {"type": "ephemeral"}}] if head else []
        user.append({"type": "text", "text": f"<transcript>\n{transcript}\n</transcript>"})
        model, effort, timeout = pick_model(mode, tech)
        thinking, output_config = reasoning(model, effort)
        if mode == "structure":
            output_config["format"] = {"type": "json_schema", "schema": STRUCTURE_SCHEMA}
        request = {"model": model, "max_tokens": 16000, "system": load_system_prompt(), "thinking": thinking,
                   "output_config": output_config, "messages": [{"role": "user", "content": user}]}
        try:
            resp = ask(self._get_client().with_options(timeout=timeout), request)
            self.last_model = resp.model
            u = resp.usage
            log(f"cleanup: {resp.model}, {u.input_tokens} in (+{u.cache_read_input_tokens or 0} cached, "
                f"+{u.cache_creation_input_tokens or 0} cache write), {u.output_tokens} out")
        except TypeError as e:  # the SDK raises this when it finds no credentials at all
            if "authentication" not in str(e):
                raise
            return transcript, "not tidied: there is no API key. To add one, run: dictate doctor"
        except anthropic.AuthenticationError:
            return transcript, "not tidied: Anthropic rejected the API key"
        except anthropic.RateLimitError:
            return transcript, "not tidied: too many requests for now (rate limited)"
        except anthropic.APIStatusError as e:
            return transcript, f"not tidied: Anthropic had a problem (HTTP {e.status_code})"
        except anthropic.APIConnectionError:
            return transcript, "not tidied: no connection to Anthropic"
        if resp.stop_reason == "refusal":
            return transcript, "not tidied: Claude declined to rewrite this"
        text = answer_text(resp)
        warning = None
        if mode == "structure" and resp.stop_reason != "max_tokens":
            try:
                text = render_structure(json.loads(text))
            except (ValueError, AttributeError, TypeError):
                return transcript, "not tidied: Claude's answer could not be read"
        if resp.stop_reason == "max_tokens":
            warning = "the tidied text was cut off"
        elif len(text.split()) > 1.5 * len(transcript.split()) + 25:
            warning = "this is much longer than what you said; Claude may have answered instead of rewriting"
        return text, warning
