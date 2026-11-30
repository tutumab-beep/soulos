from django.shortcuts import render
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

    return render(request, "system_apps/dashboard_app/home.html", context)
