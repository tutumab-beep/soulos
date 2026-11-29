from django.shortcuts import render
from django.utils import timezone
from datetime import timedelta


def _safe(fn, default):
    try:
        return fn()
    except Exception:
        return default


def home(request):
    """SoulOS Control Center — aggregates a live snapshot across modules.

    Every block is defensive: a missing/renamed module never breaks the dashboard.
    """
    reality_summary = {
        "emerging_strengths": [],
        "growth_blockers": [],
        "thought_count": 0,
        "summary": "",
    }

    context = {
        "reality_summary": reality_summary,
        "thoughts_today": 0,
        "today_plan": None,
        "recent_soullog": [],
        "healing_sessions": [],
        "healing_count": 0,
        "active_journeys": 0,
        "active_anticipations": [],
        "active_anticipations_count": 0,
        "awareness_last": None,
        "recent_insight": None,
        "recent_reflection": None,
        "recent_wins": "",
        "alignment_progress": 0,
    }

    if not request.user.is_authenticated:
        return render(request, "system_apps/dashboard_app/home.html", context)

    user = request.user
    today = timezone.now().date()

    # Current Reality summary
    context["reality_summary"] = _safe(
        lambda: __import__(
            "current_reality.services.reality_engine", fromlist=["analyze_for_user"]
        ).analyze_for_user(user, "today"),
        reality_summary,
    )

    # Today's alignment / thoughts captured today
    def _alignment():
        from daily_alignment.models import DailyPlan, DailyTask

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

    # Recent SoulLog activity (global model — no user FK)
    def _soullog():
        from soullog.models import SoulLog

        return list(SoulLog.objects.order_by("-created_at")[:3])

    context["recent_soullog"] = _safe(_soullog, [])

    # Healing progress
    def _healing():
        from Core_healing_path.models import HealingLog, TransformationJourney

        sessions = list(HealingLog.objects.filter(user=user)[:3])
        count = HealingLog.objects.filter(user=user).count()
        active = TransformationJourney.objects.filter(
            user=user, status="active"
        ).count()
        return sessions, count, active

    sessions, count, active = _safe(_healing, ([], 0, 0))
    context["healing_sessions"] = sessions
    context["healing_count"] = count
    context["active_journeys"] = active

    # Active anticipations
    def _anticipate():
        from soul_anticipate.models import Anticipation

        waiting = list(Anticipation.objects.filter(user=user, status="waiting")[:3])
        return waiting, Anticipation.objects.filter(user=user, status="waiting").count()

    waiting, waiting_count = _safe(_anticipate, ([], 0))
    context["active_anticipations"] = waiting
    context["active_anticipations_count"] = waiting_count

    # Awareness status (last recall)
    def _awareness():
        from awareness_recall.models import AwarenessRecall

        return AwarenessRecall.objects.filter(user=user).first()

    context["awareness_last"] = _safe(_awareness, None)

    # Recent insight + recent wins (reflection)
    def _insight():
        from Core_healing_path.models import InsightCapture
        from daily_alignment.models import DailyReflection

        insight = InsightCapture.objects.filter(user=user).first()
        reflection = DailyReflection.objects.filter(user=user, date=today).first()
        wins = ""
        if reflection and reflection.wins:
            wins = reflection.wins
        return insight, reflection, wins

    insight, reflection, wins = _safe(_insight, (None, None, ""))
    context["recent_insight"] = insight
    context["recent_reflection"] = reflection
    context["recent_wins"] = wins

    return render(request, "system_apps/dashboard_app/home.html", context)
