from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.utils import timezone


def _safe(fn, default):
    try:
        return fn()
    except Exception:
        return default


def home(request):
    """SoulOS Control Center — a single, clear answer to "What matters right now?"

    The dashboard is a control center, not a report: Current Reality (the six
    universal dimensions, condensed) plus Quick Actions. Everything else lives
    inside its own module. Every block is defensive so a missing or renamed
    module never breaks the dashboard.
    """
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
    }

    if not request.user.is_authenticated:
        return render(request, "system_apps/dashboard_app/home.html", context)

    user = request.user
    today = timezone.now().date()

    # Current Reality (single source of truth: universal_engine)
    context["reality"] = _safe(
        lambda: __import__(
            "current_reality.services.universal_engine", fromlist=["build_reality"]
        ).build_reality(user, "today"),
        reality,
    )

    # Today's alignment / thoughts captured today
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
    context["timeline"] = timeline
    context["alignment_info"] = _safe(
        lambda: alignment_gap(user), {"score": None, "lines": []}
    )
    context["desired_future"] = _safe(lambda: get_desired_future(user), {})
    context["past_themes"] = (timeline.get("past") or {}).get("themes", [])
    context["past_insight"] = ""
    _insights = (timeline.get("past") or {}).get("insights") or []
    if _insights:
        context["past_insight"] = _insights[0].content
    _diaries = (timeline.get("past") or {}).get("diaries") or []
    context["past_diary_count"] = len(_diaries)
    context["past_latest_diary_date"] = (
        getattr(_diaries[0], "date", None) if _diaries else None
    )
    _milestones = (timeline.get("future") or {}).get("milestones") or []
    context["next_milestone"] = next(
        (m for m in _milestones if not m.get("done")), None
    ) or (_milestones[0] if _milestones else None)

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
        request, "system_apps/dashboard_app/life_timeline.html", {"timeline": timeline}
    )
