from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone


def _safe(fn, default):
    try:
        return fn()
    except Exception:
        return default


def _reflection_signals(user, scope="30d"):
    def _load():
        from soul_reflection.integrations import (
            empty_reflection_signals,
            get_reflection_signals,
        )

        if user is None or not getattr(user, "is_authenticated", False):
            return empty_reflection_signals()
        return get_reflection_signals(user, scope=scope)

    return _safe(
        _load,
        {
            "draft_count": 0,
            "completed_count": 0,
            "insight_count": 0,
            "dream_count": 0,
            "open_questions": 0,
            "latest_reflection_at": None,
            "latest_dream_date": None,
            "insight_kinds": {},
            "items": [],
        },
    )


def _extract_theme_counts(past_data):
    """Return list of {'label': str, 'count': int | None} safely."""
    raw = (past_data or {}).get("theme_counts") or (past_data or {}).get("top_themes")
    items = []
    if isinstance(raw, dict):
        for k, v in raw.items():
            items.append({"label": str(k), "count": v})
    elif isinstance(raw, (list, tuple)):
        for entry in raw:
            if isinstance(entry, dict):
                label = entry.get("label") or entry.get("theme") or entry.get("name")
                if label:
                    items.append({"label": str(label), "count": entry.get("count")})
            elif isinstance(entry, (list, tuple)) and len(entry) >= 2:
                items.append({"label": str(entry[0]), "count": entry[1]})
    return items[:5]


def _summarize_present(reality, present_data, thoughts_today, plan):
    """Build concrete Present card data from reality + timeline + today's plan."""
    present_data = present_data or {}
    attention = str((reality or {}).get("attention") or "").strip()
    friction = str((reality or {}).get("friction") or "").strip()
    recent_insight = str((reality or {}).get("recent_insight") or "").strip()
    suggested_focus = str((reality or {}).get("suggested_focus") or "").strip()

    # Avoid repeating the hero's Suggested Focus verbatim inside Present's Friction line.
    if friction and suggested_focus and friction.lower() in suggested_focus.lower():
        friction = ""

    healing_step = (
        present_data.get("healing_step")
        or present_data.get("active_healing")
        or present_data.get("core_healing")
        or ""
    )
    if isinstance(healing_step, dict):
        healing_step = healing_step.get("title") or healing_step.get("name") or ""

    open_items = present_data.get("open_items")
    if open_items is None and plan is not None:
        open_items = _safe(lambda: plan.tasks.filter(completed=False).count(), None)

    return {
        "attention": attention,
        "friction": friction,
        "recent_insight": recent_insight,
        "suggested_focus": suggested_focus,
        "healing_step": str(healing_step).strip(),
        "thoughts_today": thoughts_today,
        "open_items": open_items,
    }


def _summarize_future(
    future_data, desired_future, alignment_info, next_milestone, user, today
):
    """Build concrete Future card data from rituals, goals, and upcoming items."""
    future_data = future_data or {}
    desired_future = desired_future or {}

    def _ritual_summary():
        from daily_alignment.models import Ritual, RitualCompletion

        ritual_ids = list(Ritual.objects.filter(user=user).values_list("id", flat=True))
        total = len(ritual_ids)
        if not total:
            return {"done": 0, "total": 0}
        done = (
            RitualCompletion.objects.filter(
                ritual_id__in=ritual_ids, date=today, completed=True
            )
            .values("ritual_id")
            .distinct()
            .count()
        )
        return {"done": done, "total": total}

    rituals = _safe(_ritual_summary, {"done": 0, "total": 0})

    upcoming = (
        future_data.get("upcoming")
        or future_data.get("next_event")
        or future_data.get("anticipate")
        or ""
    )
    if isinstance(upcoming, dict):
        upcoming = upcoming.get("title") or upcoming.get("label") or ""

    score = (alignment_info or {}).get("score")
    if score is None:
        score = desired_future.get("alignment")

    return {
        "goal_title": desired_future.get("title") or future_data.get("goal") or "",
        "alignment_score": score,
        "rituals_done": rituals["done"],
        "rituals_total": rituals["total"],
        "next_milestone": next_milestone,
        "upcoming": str(upcoming).strip(),
    }


def home(request):
    """SoulOS Control Center — a single, clear answer to 'What matters right now?'"""
    reality = {
        "attention": "",
        "meaning": "",
        "friction": "",
        "direction": "",
        "patterns": "",
        "change": "",
        "recent_insight": "",
        "suggested_focus": "",
    }

    context = {
        "reality": reality,
        "thoughts_today": 0,
        "today_plan": None,
        "alignment_progress": 0,
        "reflection_signals": _reflection_signals(None, scope="30d"),
        "past_summary": {
            "themes": [],
            "theme_counts": [],
            "insight": "",
            "diary_count": 0,
            "latest_diary_date": None,
        },
        "present_summary": {
            "attention": "",
            "friction": "",
            "recent_insight": "",
            "suggested_focus": "",
            "healing_step": "",
            "thoughts_today": 0,
            "open_items": None,
        },
        "future_summary": {
            "goal_title": "",
            "alignment_score": None,
            "rituals_done": 0,
            "rituals_total": 0,
            "next_milestone": None,
            "upcoming": "",
        },
    }

    if not request.user.is_authenticated:
        return render(request, "system_apps/dashboard_app/home.html", context)

    user = request.user
    today = timezone.now().date()

    def _load_reality():
        from current_reality.services.universal_engine import build_reality

        return build_reality(user, "today")

    context["reality"] = _safe(_load_reality, reality)
    context["reflection_signals"] = _reflection_signals(user, scope="30d")

    def _alignment():
        from daily_alignment.models import DailyPlan

        plan = DailyPlan.objects.filter(user=user, date=today).first()
        thoughts = 0
        priorities_total = 0
        priorities_done = 0
        if plan:
            thoughts = plan.tasks.count()
            priorities_total = plan.priorities.count()
            priorities_done = plan.priorities.filter(completed=True).count()
        progress = (
            int(priorities_done / priorities_total * 100) if priorities_total else 0
        )
        return plan, thoughts, progress

    plan, thoughts, progress = _safe(_alignment, (None, 0, 0))
    context["today_plan"] = plan
    context["thoughts_today"] = thoughts
    context["alignment_progress"] = progress

    from .life import alignment_gap, build_timeline, get_desired_future

    timeline = _safe(lambda: build_timeline(user), {})
    past_data = timeline.get("past") or {}
    present_data = timeline.get("present") or {}
    future_data = timeline.get("future") or {}

    alignment_info = _safe(lambda: alignment_gap(user), {"score": None, "lines": []})
    desired_future = _safe(lambda: get_desired_future(user), {})

    context["timeline"] = timeline
    context["alignment_info"] = alignment_info
    context["desired_future"] = desired_future

    past_themes = past_data.get("themes", [])
    past_theme_counts = _extract_theme_counts(past_data)
    _insights = past_data.get("insights") or []
    past_insight = getattr(_insights[0], "content", "") if _insights else ""
    _diaries = past_data.get("diaries") or []
    past_diary_count = len(_diaries)
    past_latest_diary_date = getattr(_diaries[0], "date", None) if _diaries else None

    context["past_themes"] = past_themes
    context["past_insight"] = past_insight
    context["past_diary_count"] = past_diary_count
    context["past_latest_diary_date"] = past_latest_diary_date
    context["past_summary"] = {
        "themes": past_themes,
        "theme_counts": past_theme_counts,
        "insight": past_insight,
        "diary_count": past_diary_count,
        "latest_diary_date": past_latest_diary_date,
    }

    _milestones = future_data.get("milestones") or []
    next_milestone = next(
        (m for m in _milestones if not m.get("done")), None
    ) or (_milestones[0] if _milestones else None)
    context["next_milestone"] = next_milestone

    context["present_summary"] = _summarize_present(
        context["reality"], present_data, thoughts, plan
    )
    context["future_summary"] = _summarize_future(
        future_data, desired_future, alignment_info, next_milestone, user, today
    )

    return render(request, "system_apps/dashboard_app/home.html", context)


@login_required
def life_timeline(request):
    """Life Timeline: Past -> Present -> Future in one view."""
    from .life import build_timeline

    timeline = _safe(
        lambda: build_timeline(request.user),
        {"past": {}, "present": {}, "future": {}, "alignment": {}},
    )
    return render(
        request,
        "system_apps/dashboard_app/life_timeline.html",
        {
            "timeline": timeline,
            "reflection_signals": _reflection_signals(request.user, scope="30d"),
        },
    )