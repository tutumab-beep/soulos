"""Stubbed integration boundaries for Soul Reflection.

This module intentionally contains NO imports from other SoulOS apps and NO
database reads or writes. Each function returns a clearly-labelled stub so a
future integration can be wired in without changing call sites. No external
network calls are made.
"""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class IntegrationStub:
    """Placeholder returned until a real integration exists."""

    key: str
    label: str
    status: str = "not_configured"
    note: str = ""
    data: dict[str, Any] = field(default_factory=dict)


def _stub(key: str, label: str, note: str) -> IntegrationStub:
    return IntegrationStub(key=key, label=label, note=note)


def prepare_soullog_context(scope: str = "summary") -> IntegrationStub:
    return _stub(
        "soullog",
        "SoulLog",
        "Not integrated. Soul Reflection does not read or write SoulLog.",
    )


def prepare_daily_alignment_context(scope: str = "summary") -> IntegrationStub:
    return _stub(
        "daily_alignment",
        "Daily Alignment",
        "Not integrated. Soul Reflection does not read or write Daily Alignment.",
    )


def prepare_soul_anticipate_context(scope: str = "summary") -> IntegrationStub:
    return _stub(
        "soul_anticipate",
        "Soul Anticipate",
        "Not integrated. Soul Reflection does not read or write Soul Anticipate.",
    )


def prepare_core_healing_context(scope: str = "summary") -> IntegrationStub:
    return _stub(
        "core_healing_path",
        "Core Healing Path",
        "Not integrated. Soul Reflection does not read or write Core Healing Path.",
    )


def prepare_integration_context(purpose: str = "summary") -> dict[str, IntegrationStub]:
    """Return stub contexts for the requested purpose (summary/dream)."""
    return {
        "soullog": prepare_soullog_context(purpose),
        "daily_alignment": prepare_daily_alignment_context(purpose),
        "soul_anticipate": prepare_soul_anticipate_context(purpose),
        "core_healing_path": prepare_core_healing_context(purpose),
    }
