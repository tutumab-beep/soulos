from datetime import timedelta
import random
import re

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .services.reality_engine import (
    analyze_for_user,
    build_rich_summary,
    thoughts_for_mode,
)
from .services.universal_engine import build_reality

MIN_INSIGHT_LENGTH = 15

TRIGGERED_LIMIT_CHOICES = [5, 10, 20, 40, 80, "all"]
DEFAULT_TRIGGERED_LIMIT = 20
MAX_TRIGGERED_LIMIT = 100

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
    "daily_alignment",
    "soullog",
    "soul_reflection",
    "core_healing_path",
    "soul_anticipate",
]

DIMENSION_CARDS_META = [
    ("ATTENTION", "Attention", "What keeps appearing?"),
    ("MEANING", "Meaning", "What feels significant?"),
    ("FRICTION", "Friction", "What creates resistance?"),
    ("DIRECTION", "Direction", "Where am I moving?"),
    ("PATTERNS", "Patterns", "What repeats?"),
    ("CHANGE", "Change", "What is different?"),
]


def _clean_preview_text(text, max_sentences=3, max_chars=260):
    """Strip leading Time/Date metadata and return up to 3 calm sentences."""
    if not text:
        return ""
    cleaned = re.sub(
        r"^\s*(time|date)\s*:\s*[^\n]+(\n|$)",
        "",
        str(text).strip(),
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return ""

    sentences = re.split(r"(?<=[.!?])\s+", cleaned)
    preview = " ".join(sentences[:max_sentences]).strip()
    if len(preview) > max_chars:
        preview = preview[:max_chars].rsplit(" ", 1)[0].rstrip(".,;:") + "…"
    return preview


def _build_reality_dimension_cards(reality):
    """Build template-ready dimension cards with triggers, per-trigger sources, and bucket items."""
    reality = reality if isinstance(reality, dict) else {}
    dims = reality.get("dimensions") or {}
    buckets = reality.get("dimension_buckets") or {}
    cards = []

    for key, label, question in DIMENSION_CARDS_META:
        dim_info = dims.get(key) or {}
        raw_value = reality.get(key.lower()) or dim_info.get("value") or ""
        triggers = dim_info.get("triggers") or []
        trigger_sources = dim_info.get("trigger_sources") or {}
        trigger_sources_list = [
            trigger_sources[tag]
            for tag in triggers
            if tag in trigger_sources
        ]
        bucket_items = buckets.get(key) or []

        cards.append({
            "key": key,
            "label": label,
            "question": question,
            "value": _clean_preview_text(raw_value, max_sentences=1, max_chars=240),
            "triggers": triggers,
            "trigger_sources": trigger_sources,
            "trigger_sources_list": trigger_sources_list,
            "bucket_items": bucket_items,
            "bucket_count": len(bucket_items),
            "source_label": dim_info.get("source_label") or "",
            "source_module": dim_info.get("source_module") or "",
            "entry_url": dim_info.get("entry_url") or "/current-reality/",
            "why": dim_info.get("why") or "",
            "is_fallback": bool(dim_info.get("is_fallback")),
        })

    return cards


def _insight_pool(titles):
    """Prefer longer, more reflective thoughts; fall back to all titles."""
    cleaned = [t.strip() for t in titles if t and t.strip()]
    reflective = [t for t in cleaned if len(t) >= MIN_INSIGHT_LENGTH]
    return reflective if reflective else cleaned


def _pick_distinct_insights(user, scope, modules=None, exclude_texts=None):
    """Pick random_thought and moment_insight without repeating when alternatives exist."""
    excluded = {t.strip().lower() for t in (exclude_texts or []) if t}
    pool = _insight_pool(thoughts_for_mode(user, scope=scope, modules=modules))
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


def _recent_discovery(user, scope, avoid_texts=None):
    """Most recent meaningful discovery/insight/observation, else recent thought."""
    from daily_alignment.models import DailyTask

    avoid = {t.strip().lower() for t in (avoid_texts or []) if t}
    qs = DailyTask.objects.filter(daily_plan__user=user).exclude(title="")
    if scope == "today":
        from daily_alignment.views import thought_capture_queryset

        qs = thought_capture_queryset(user).exclude(title="")
    elif scope != "all":
        days = {"7d": 7, "14d": 14, "30d": 30, "60d": 60, "90d": 90}.get(scope, 30)
        cutoff = timezone.now() - timedelta(days=days)
        qs = qs.filter(created_at__gte=cutoff)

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


def _triggered_limit(request):
    """Parse selectable limit: 5, 10, 20, 40, 80, or 'all' (capped at MAX_TRIGGERED_LIMIT)."""
    raw = (request.GET.get("limit") or "").strip().lower()
    if raw == "all":
        return "all"
    try:
        val = int(raw)
    except (TypeError, ValueError):
        return DEFAULT_TRIGGERED_LIMIT
    if val <= 0:
        return DEFAULT_TRIGGERED_LIMIT
    return min(val, MAX_TRIGGERED_LIMIT)


@login_required
def index(request):
    scope = _scope(request)
    source = _source(request)
    triggered_limit = _triggered_limit(request)
    modules = None if source == "all" else [source]

    analysis = analyze_for_user(request.user, scope=scope, modules=modules)
    rich = build_rich_summary(
        analysis,
        thoughts_for_mode(request.user, scope=scope, modules=modules),
    )
    reality = build_reality(request.user, scope=scope, modules=modules)

    reality_preview = {}
    if isinstance(reality, dict):
        reality_preview = {
            "attention": _clean_preview_text(reality.get("attention"), max_sentences=3, max_chars=240),
            "friction": _clean_preview_text(reality.get("friction"), max_sentences=3, max_chars=220),
            "direction": _clean_preview_text(reality.get("direction"), max_sentences=3, max_chars=200),
            "dashboard_preview": reality.get("dashboard_preview") or [],
        }

    reality_dimension_cards = _build_reality_dimension_cards(reality)
    all_triggered = reality.get("triggered_sentences") if isinstance(reality, dict) else []
    triggered_total = len(all_triggered)
    if triggered_limit == "all":
        triggered_sentences = all_triggered[:MAX_TRIGGERED_LIMIT]
    else:
        triggered_sentences = all_triggered[:triggered_limit]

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
        modules=modules,
        exclude_texts=avoid_headlines + [recent_insight],
    )

    unique_scopes = list(dict.fromkeys(SCOPES))

    context = {
        "scope": scope,
        "source": source,
        "scopes": unique_scopes,
        "scope_labels": SCOPE_LABELS,
        "sources": SOURCES,
        "analysis": analysis,
        "rich": rich,
        "reality": reality,
        "reality_preview": reality_preview,
        "reality_dimension_cards": reality_dimension_cards,
        "triggered_sentences": triggered_sentences,
        "triggered_total": triggered_total,
        "triggered_limit": triggered_limit,
        "triggered_limit_choices": TRIGGERED_LIMIT_CHOICES,
        "max_triggered_limit": MAX_TRIGGERED_LIMIT,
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
    source = _source(request)
    modules = None if source == "all" else [source]
    pool = _insight_pool(thoughts_for_mode(request.user, scope=mode, modules=modules))
    current = (request.POST.get("current") or "").strip().lower()
    candidates = [t for t in pool if t.lower() != current] or pool
    return JsonResponse({"text": random.choice(candidates) if candidates else ""})


def _past_influence(user):
    try:
        from system_apps.dashboard_app.life import past_influence as _pi
        return _pi(user)
    except Exception:
        return {"diaries": [], "themes": [], "healing_insights": []}