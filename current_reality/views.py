import random

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST

from .services.reality_engine import (
    analyze_for_user,
    build_rich_summary,
    thoughts_for_mode,
)
from .services.universal_engine import build_reality

MIN_INSIGHT_LENGTH = 15

SCOPES = ["today", "7d", "14d", "30d", "60d", "90d", "all"]
SCOPE_LABELS = {
    "today": "Today",
    "7d": "Last 7 Days",
    "14d": "Last 14 Days",
    "30d": "Last 30 Days",
    "60d": "Last 60 Days",
    "90d": "Last 90 Days",
    "all": "All Time",
}
SOURCES = [
    "all",
    "thought_capture",
    "soullog",
    "daily_alignment",
    "soul_navigation",
    "soul_anticipate",
    "core_healing_path",
]


def _insight_pool(titles):
    """Prefer longer, more reflective thoughts; fall back to all titles."""
    cleaned = [t.strip() for t in titles if t and t.strip()]
    reflective = [t for t in cleaned if len(t) >= MIN_INSIGHT_LENGTH]
    return reflective if reflective else cleaned


def _pick_distinct_insights(user, scope, exclude_texts=None):
    """Pick random_thought and moment_insight without repeating when alternatives exist."""
    excluded = {t.strip().lower() for t in (exclude_texts or []) if t}
    pool = _insight_pool(thoughts_for_mode(user, scope=scope))
    if not pool:
        return "", ""

    candidates = [t for t in pool if t.lower() not in excluded] or pool
    random_thought = random.choice(candidates)

    remaining = [
        t for t in pool
        if t.lower() != random_thought.lower() and t.lower() not in excluded
    ]
    if not remaining:
        remaining = [t for t in pool if t.lower() != random_thought.lower()]

    moment_insight = random.choice(remaining) if remaining else random_thought
    return random_thought, moment_insight


def _recent_discovery(user, mode, avoid_texts=None):
    """Most recent meaningful discovery/insight/observation, else recent thought."""
    from daily_alignment.models import DailyTask

    avoid = {t.strip().lower() for t in (avoid_texts or []) if t}
    qs = DailyTask.objects.filter(daily_plan__user=user).exclude(title="")
    if mode != "all":
        from daily_alignment.views import thought_capture_queryset

        qs = thought_capture_queryset(user).exclude(title="")

    preferred = list(
        qs.filter(thought_type__in=["DISCOVERY", "INSIGHT", "OBSERVATION"])
        .order_by("-created_at")
        .values_list("title", flat=True)[:10]
    )
    for title in preferred:
        if title.strip().lower() not in avoid:
            return title

    entries = list(qs.order_by("-created_at").values_list("title", flat=True)[:10])
    for title in entries:
        if title.strip().lower() not in avoid:
            return title

    if preferred:
        return preferred[0]
    return entries[0] if entries else ""


def _mode(request):
    return "all" if request.GET.get("mode") == "all" else "today"


def _scope(request):
    scope = request.GET.get("scope")
    return scope if scope in SCOPES else "today"


def _source(request):
    source = request.GET.get("source")
    return source if source in SOURCES else "all"


@login_required
def index(request):
    scope = _scope(request)
    source = _source(request)
    analysis = analyze_for_user(request.user, scope=scope)
    rich = build_rich_summary(analysis, thoughts_for_mode(request.user, scope=scope))
    reality = build_reality(request.user, scope=scope)

    breakdown = [
        {"theme": theme, "count": count}
        for theme, count in analysis["theme_breakdown"].items()
        if count > 0
    ]
    breakdown.sort(key=lambda item: item["count"], reverse=True)

    evidence = analysis["evidence"]

    strengths = [
        {"name": name, "why": evidence.get(name, [])}
        for name in analysis["emerging_strengths"]
    ]
    blockers = [
        {"name": name, "why": evidence.get(name, [])}
        for name in analysis["growth_blockers"]
        if evidence.get(name)
    ]

    avoid_headlines = [
        rich.get("meaning") if isinstance(rich, dict) else "",
        reality.get("suggested_focus") if isinstance(reality, dict) else "",
    ]
    recent_insight = _recent_discovery(request.user, scope, avoid_texts=avoid_headlines)
    random_thought, moment_insight = _pick_distinct_insights(
        request.user,
        scope,
        exclude_texts=avoid_headlines + [recent_insight],
    )

    context = {
        "scope": scope,
        "source": source,
        "scopes": SCOPES,
        "scope_labels": SCOPE_LABELS,
        "sources": SOURCES,
        "analysis": analysis,
        "rich": rich,
        "reality": reality,
        "breakdown": breakdown,
        "strengths": strengths,
        "blockers": blockers,
        "source_count": analysis["thought_count"],
        "random_thought": random_thought,
        "recent_insight": recent_insight,
        "moment_insight": moment_insight,
        "past_influence": _past_influence(request.user),
    }
    return render(request, "current_reality/index.html", context)


@login_required
@require_POST
def next_insight(request):
    mode = "all" if request.POST.get("mode") == "all" else "today"
    pool = _insight_pool(thoughts_for_mode(request.user, scope=mode))
    current = (request.POST.get("current") or "").strip().lower()
    candidates = [t for t in pool if t.lower() != current] or pool
    return JsonResponse({"text": random.choice(candidates) if candidates else ""})


def _past_influence(user):
    try:
        from system_apps.dashboard_app.life import past_influence as _pi
        return _pi(user)
    except Exception:
        return {"diaries": [], "themes": [], "healing_insights": []}