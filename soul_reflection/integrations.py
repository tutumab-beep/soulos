"""Integration boundaries for Soul Reflection.

Stubbed cross-app context helpers remain intentionally free of imports from
other SoulOS apps and perform no database reads or writes. Read-only
reflection signal helpers query only `soul_reflection` models; optional
alignment context helpers safely read `daily_alignment` when available.
"""

from dataclasses import dataclass, field
from typing import Any

from django.utils import timezone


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


def get_alignment_context(user) -> dict[str, Any]:
    """Read-only active alignment context from Daily Alignment for prompt hints."""
    empty = {
        "has_active_future": False,
        "direction": "",
        "future_statement": "",
        "why_it_matters": "",
        "today_intention": "",
        "today_mantra": "",
    }
    if user is None or not getattr(user, "is_authenticated", False):
        return empty

    try:
        from daily_alignment.models import DailyPlan, DesiredFuture

        active_future = (
            DesiredFuture.objects.filter(user=user, is_active=True)
            .order_by("-updated_at")
            .first()
        )
        today = timezone.now().date()
        plan = DailyPlan.objects.filter(user=user, date=today).first()

        return {
            "has_active_future": bool(active_future),
            "direction": active_future.direction if active_future else "",
            "future_statement": active_future.future_statement if active_future else "",
            "why_it_matters": active_future.why_it_matters if active_future else "",
            "today_intention": plan.intention if plan else "",
            "today_mantra": plan.mantra if plan else "",
        }
    except Exception:
        return empty


def _scope_since(scope: str):
    now = timezone.now()
    days = {
        "today": 1,
        "7d": 7,
        "14d": 14,
        "30d": 30,
        "60d": 60,
        "90d": 90,
    }.get(scope)
    if days is None:
        return None
    if scope == "today":
        return now.replace(hour=0, minute=0, second=0, microsecond=0)
    return now - timezone.timedelta(days=days)


def empty_reflection_signals() -> dict[str, Any]:
    return {
        "draft_count": 0,
        "completed_count": 0,
        "insight_count": 0,
        "dream_count": 0,
        "open_questions": 0,
        "latest_reflection_at": None,
        "latest_dream_date": None,
        "insight_kinds": {},
        "items": [],
    }


def get_reflection_signals(user, scope: str = "30d") -> dict[str, Any]:
    """Read-only summary of Soul Reflection activity for dashboards/analytics."""
    if user is None or not getattr(user, "is_authenticated", False):
        return empty_reflection_signals()

    from .models import Dream, Insight, Reflection

    since = _scope_since(scope)
    reflections = Reflection.objects.for_user(user)
    dreams = Dream.objects.for_user(user)
    insights = Insight.objects.for_user(user)

    if since is not None:
        reflections = reflections.filter(updated_at__gte=since)
        insights = insights.filter(created_at__gte=since)
        dreams = dreams.filter(created_at__gte=since)

    draft_count = reflections.filter(status__in=["draft", "in_progress"]).count()
    completed_count = reflections.filter(status="completed").count()

    insight_rows = list(insights.values("kind", "content", "created_at")[:50])
    insight_kinds: dict[str, int] = {}
    open_questions = 0
    for row in insight_rows:
        kind = row["kind"]
        insight_kinds[kind] = insight_kinds.get(kind, 0) + 1
        if kind == "open_question":
            open_questions += 1

    latest_reflection = reflections.order_by("-updated_at").values("updated_at").first()
    latest_dream = (
        dreams.order_by("-dream_date", "-created_at").values("dream_date").first()
    )

    items: list[dict[str, Any]] = []
    for r in reflections.values("id", "status", "category", "updated_at")[:25]:
        items.append(
            {
                "module": "soul_reflection",
                "kind": "draft" if r["status"] != "completed" else "reflection",
                "category": r["category"],
                "timestamp": r["updated_at"],
            }
        )
    for row in insight_rows[:25]:
        items.append(
            {
                "module": "soul_reflection",
                "kind": f"insight_{row['kind']}",
                "category": row["kind"],
                "timestamp": row["created_at"],
            }
        )

    return {
        "draft_count": draft_count,
        "completed_count": completed_count,
        "insight_count": len(insight_rows),
        "dream_count": dreams.count(),
        "open_questions": open_questions,
        "latest_reflection_at": (
            latest_reflection["updated_at"] if latest_reflection else None
        ),
        "latest_dream_date": latest_dream["dream_date"] if latest_dream else None,
        "insight_kinds": insight_kinds,
        "items": items,
    }