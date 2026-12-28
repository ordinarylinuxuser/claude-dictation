"""Speech to text with faster-whisper, steered by the project's glossary."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from .audio import load_wav
from .config import LANGUAGE, WHISPER_BEAM, WHISPER_COMPUTE, WHISPER_DEVICE, WHISPER_MODEL, WHISPER_THREADS, log

# The exact files of the models the settings name, so none can change unnoticed. Another model is used as it is found.
REVISIONS = {
    "small.en": "d1d751a5f8271d482d14ca55d9e2deeebbae577f",
    "large-v3-turbo": "0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf",
    "distil-large-v3.5": "9793ccc07920e0f830e1dba0343efcdf0ef8c903",
}


class Transcriber:
    """Holds the Whisper model; load once (about 1 s) and reuse."""

    def __init__(self) -> None:
        self.model: Any = None  # a WhisperModel, whose package is only in the environment the installer makes

    def load(self) -> None:
        """Loads the model, if it is not loaded yet."""
        if self.model:
            return
        from faster_whisper import WhisperModel

        t = time.monotonic()
        for local in (True, False):  # once it is here, nothing is asked of Hugging Face
            try:
                self.model = WhisperModel(WHISPER_MODEL, device=WHISPER_DEVICE, compute_type=WHISPER_COMPUTE,
                                          cpu_threads=WHISPER_THREADS, revision=REVISIONS.get(WHISPER_MODEL),
                                          local_files_only=local)
                break
            except (OSError, RuntimeError, ValueError):  # not here yet, or only in part
                if not local:
                    raise
        log(f"loaded Whisper {WHISPER_MODEL} ({WHISPER_DEVICE}/{WHISPER_COMPUTE}) in {time.monotonic() - t:.1f}s")

    def __call__(self, path: Path, terms: list[str]) -> str:
        self.load()
        audio = load_wav(path)
        # The glossary goes in as "text said just before", which biases Whisper toward those spellings.
        hint = ("Glossary: " + ", ".join(terms))[:600] if terms else None
        segments, _ = self.model.transcribe(
            audio, language=LANGUAGE or None, beam_size=WHISPER_BEAM,
            vad_filter=True, initial_prompt=hint, condition_on_previous_text=False)
        text = " ".join(s.text.strip() for s in segments).strip()
        if hint and text.startswith("Glossary:"):  # hallucinated echo of the hint on silence
            return ""
        return text
