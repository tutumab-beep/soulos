import random

from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from .services.reality_engine import (
    analyze_for_user,
    thoughts_for_mode,
    build_rich_summary,
)
from .services.universal_engine import build_reality

MIN_INSIGHT_LENGTH = 15

SCOPES = ["today", "7d", "30d", "90d", "all"]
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
    reflective = [t for t in titles if len(t.strip()) >= MIN_INSIGHT_LENGTH]
    return reflective if reflective else titles


def _random_thought(user, mode):
    pool = _insight_pool(thoughts_for_mode(user, mode))
    return random.choice(pool) if pool else ""


def _recent_discovery(user, mode):
    """Most recent meaningful discovery/insight/observation, else recent thought."""
    from daily_alignment.models import DailyTask

    qs = DailyTask.objects.filter(daily_plan__user=user).exclude(title="")
    if mode != "all":
        from daily_alignment.views import thought_capture_queryset

        qs = thought_capture_queryset(user).exclude(title="")
    preferred = (
        qs.filter(thought_type__in=["DISCOVERY", "INSIGHT", "OBSERVATION"])
        .order_by("-created_at")
        .first()
    )
    if preferred:
        return preferred.title
    entry = qs.order_by("-created_at").first()
    return entry.title if entry else ""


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

    context = {
        "scope": scope,
        "source": source,
        "scopes": SCOPES,
        "sources": SOURCES,
        "analysis": analysis,
        "rich": rich,
        "reality": reality,
        "breakdown": breakdown,
        "strengths": strengths,
        "blockers": blockers,
        "source_count": analysis["thought_count"],
        "random_thought": _random_thought(request.user, scope),
        "recent_insight": _recent_discovery(request.user, scope),
        "moment_insight": _random_thought(request.user, scope),
        "past_influence": _past_influence(request.user),
    }
    return render(request, "current_reality/index.html", context)


@login_required
@require_POST
def next_insight(request):
    mode = "all" if request.POST.get("mode") == "all" else "today"
    return JsonResponse({"text": _random_thought(request.user, mode)})


def _past_influence(user):
    try:
        from system_apps.dashboard_app.life import past_influence as _pi
        return _pi(user)
    except Exception:
        return {"diaries": [], "themes": [], "healing_insights": []}
