"""Stubbed AI boundaries for Soul Reflection.

No external API calls, no fake output, and no writes to any other SoulOS module.
Every entry point returns None (or a False flag) so callers can show a neutral
"not available yet" state. Later implementations can replace the bodies.
"""

from dataclasses import dataclass


AI_ENABLED = False


@dataclass(frozen=True)
class AIResult:
    available: bool
    text: str | None = None
    reason: str = ""


def is_ai_available() -> bool:
    return AI_ENABLED


def _stub(reason: str) -> AIResult:
    return AIResult(available=False, reason=reason)


def generate_prompt_hint(prompt: str) -> AIResult:
    return _stub("AI assistance is not configured yet.")


def suggest_interpretation(context: str) -> AIResult:
    return _stub("AI assistance is not configured yet.")


def summarize_reflection(reflection_id) -> AIResult:
    return _stub("AI assistance is not configured yet.")
