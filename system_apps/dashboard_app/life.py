"""Life Timeline framework helpers — Past · Present · Future for SoulOS.

Single place that reads across modules (SoulLog/Daily Diary, Current
Reality, Daily Alignment, Core Healing, Soul Anticipate) so the
dashboard, timeline page, analysis and other screens agree.
All functions are defensive: a missing module never breaks the page.
"""

from collections import Counter
from datetime import timedelta
import re

from django.utils import timezone


def _safe(fn, default):
    try:
        return fn()
    except Exception:
        return default


def _clean_text(text, max_sentences=3, max_chars=240):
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


def _map_themes_to_triggers(themes):
    triggers = []
    try:
        from current_reality.services.reality_engine import (
            map_themes_to_universal_triggers,
        )

        triggers = map_themes_to_universal_triggers(themes or [])
    except Exception:
        triggers = []
    return triggers


def get_desired_future(user):
    """Desired Future: Daily Alignment DesiredFuture, else the active
    Soul Anticipate FutureDirection. Returns a plain dict or {}."""

    def from_alignment():
        from daily_alignment.models import DesiredFuture

        f = (
            DesiredFuture.objects.filter(user=user, is_active=True)
            .order_by("-updated_at")
            .first()
            or DesiredFuture.objects.filter(user=user).order_by("-updated_at").first()
        )
        if f:
            return {
                "direction": f.direction,
                "why": f.why_it_matters,
                "statement": f.future_statement,
                "source": "Daily Alignment",
            }
        return {}

    def from_anticipate():
        from soul_anticipate.models import FutureDirection

        d = (
            FutureDirection.objects.filter(user=user)
            .order_by("-is_active", "-created_at")
            .first()
        )
        if d:
            return {
                "direction": d.title,
                "why": d.why_important,
                "statement": d.chosen_future,
                "source": "Soul Anticipate",
                "target_date": d.target_date,
            }
        return {}

    return _safe(from_alignment, {}) or _safe(from_anticipate, {})


def alignment_score(user):
    """0-100 alignment between Current Reality and Desired Future.

    Blend of: latest Soul Anticipate alignment rating (1-10 -> x10),
    today's priority completion, today's task completion, and recent
    Core Healing clarity/intensity. Returns (score_or_None, explanation).
    """
    parts, weights = [], []

    def anticipate_part():
        from soul_anticipate.models import AlignmentEntry

        e = (
            AlignmentEntry.objects.filter(future_direction__user=user)
            .order_by("-entry_date")
            .first()
        )
        return e.alignment_rating * 10 if e else None

    def today_part():
        from daily_alignment.models import DailyPlan

        plan = DailyPlan.objects.filter(user=user, date=timezone.localdate()).first()
        if not plan:
            return None
        vals = []
        if plan.priorities.exists():
            vals.append(
                plan.priorities.filter(completed=True).count()
                / plan.priorities.count()
                * 100
            )
        if plan.tasks.exists():
            vals.append(
                plan.tasks.filter(completed=True).count() / plan.tasks.count() * 100
            )
        return sum(vals) / len(vals) if vals else None

    def healing_part():
        from Core_healing_path.models import HealingLog

        log = (
            HealingLog.objects.filter(user=user, stage="clarity_flow")
            .order_by("-created_at")
            .first()
        )
        return log.intensity * 10 if log else None

    for fn, w in [(anticipate_part, 3), (today_part, 2), (healing_part, 1)]:
        v = _safe(fn, None)
        if v is not None:
            parts.append(v * w)
            weights.append(w)
    if not weights:
        return (
            None,
            "Set a Desired Future and capture activity to see your alignment score.",
        )
    score = round(sum(parts) / sum(weights))
    return max(0, min(100, score)), ""


def alignment_gap(user):
    """Human-readable gap explanation for the dashboard/timeline."""
    future = get_desired_future(user)
    score, _ = alignment_score(user)
    gap_lines = []
    reality = _safe(
        lambda: __import__(
            "current_reality.services.universal_engine", fromlist=["build_reality"]
        ).build_reality(user, "today"),
        {},
    )
    if future:
        gap_lines.append(
            f"You said you want: {future.get('direction') or future.get('statement')}"
        )
    friction = _clean_text((reality or {}).get("friction", ""), max_sentences=2, max_chars=180)
    friction_triggers = ((reality or {}).get("dimensions") or {}).get("FRICTION", {}).get("triggers") or []
    if friction:
        tag_suffix = f" [{', '.join(friction_triggers[:2])}]" if friction_triggers else ""
        gap_lines.append(f"Current Reality shows: {friction}{tag_suffix}")
    if score is not None:
        if score < 40:
            focus = "Start small: complete one aligned action today instead of aiming for perfection."
        elif score < 70:
            focus = "Keep momentum: one aligned priority completed today moves the gap."
        else:
            focus = "You are close — protect the habits that are already working."
        gap_lines.append(f"Alignment gap ({score}% aligned). Suggested focus: {focus}")
    return {
        "future": future,
        "score": score,
        "lines": gap_lines,
        "reality_friction": friction,
        "reality_friction_triggers": friction_triggers,
    }


def _themes(counter_n=5):
    return (
        [t for t, _ in counter_n.most_common(5)]
        if hasattr(counter_n, "most_common")
        else list(counter_n)
    )


def build_timeline(user):
    """Past -> Present -> Future data for the Life Timeline page."""
    today = timezone.localdate()

    def past_diaries():
        from soullog.models import DailyDiary

        return list(
            DailyDiary.objects.filter(user=user, date__lt=today).order_by("-date")[:10]
        )

    def recent_insights():
        from soullog.models import SoulLog

        return list(
            SoulLog.objects.filter(user=user, entry_type="INSIGHT").order_by(
                "-created_at"
            )[:5]
        )

    def healing_insights():
        from Core_healing_path.models import InsightCheck, HealingLog

        items = []
        for ic in InsightCheck.objects.filter(user=user).order_by("-created_at")[:3]:
            if ic.key_understanding:
                items.append(ic.key_understanding)
        for log in HealingLog.objects.filter(user=user, stage="clarity_flow").order_by(
            "-created_at"
        )[:3]:
            txt = log.understanding or log.entry
            if txt:
                items.append(txt)
        return items[:5]

    def theme_counter():
        from soullog.models import DailyDiary

        c = Counter()
        for themes in DailyDiary.objects.filter(user=user).values_list(
            "themes", flat=True
        ):
            c.update(themes or [])
        return c

    def milestones():
        out = []

        def anticipate_ms():
            from soul_anticipate.models import Milestone

            return [
                {
                    "title": m.title,
                    "date": m.completed_date or m.created_at.date(),
                    "done": m.completed,
                }
                for m in Milestone.objects.filter(future_direction__user=user).order_by(
                    "-created_at"
                )[:5]
            ]

        out += _safe(anticipate_ms, [])

        def journeys():
            from Core_healing_path.models import TransformationJourney

            return [
                {
                    "title": "Core Healing journey completed",
                    "date": j.completed_at.date(),
                    "done": True,
                }
                for j in TransformationJourney.objects.filter(
                    user=user, status="completed"
                ).order_by("-completed_at")[:3]
            ]

        out += _safe(journeys, [])
        return sorted(out, key=lambda x: x["date"], reverse=True)[:8]

    def alignment_trend():
        def f():
            from soul_anticipate.models import AlignmentEntry

            qs = AlignmentEntry.objects.filter(future_direction__user=user).order_by(
                "entry_date"
            )[:12]
            return [(e.entry_date.isoformat(), e.alignment_rating * 10) for e in qs]

        return _safe(f, [])

    def future_directions():
        out = []
        df = get_desired_future(user)
        if df:
            out.append(df)

        def anticipate_dirs():
            from soul_anticipate.models import FutureDirection

            return [
                {
                    "direction": d.title,
                    "why": d.why_important,
                    "statement": d.chosen_future,
                    "source": "Soul Anticipate",
                    "target_date": d.target_date,
                }
                for d in FutureDirection.objects.filter(user=user).order_by(
                    "-is_active", "-created_at"
                )[:3]
            ]

        out += [
            d
            for d in _safe(anticipate_dirs, [])
            if d["direction"] != df.get("direction")
        ]
        return out

    def present():
        reality = _safe(
            lambda: __import__(
                "current_reality.services.universal_engine", fromlist=["build_reality"]
            ).build_reality(user, "today"),
            {},
        )

        def today_plan():
            from daily_alignment.models import DailyPlan

            return DailyPlan.objects.filter(user=user, date=today).first()

        def active_healing_step():
            from Core_healing_path.models import HealingLog

            log = HealingLog.objects.filter(user=user).order_by("-created_at").first()
            if not log:
                return ""
            return log.limiting_belief or log.understanding or log.entry or ""

        plan = _safe(today_plan, None)
        open_tasks = None
        if plan is not None:
            open_tasks = _safe(lambda: plan.tasks.filter(completed=False).count(), None)

        return {
            "reality": reality,
            "reality_preview": (reality or {}).get("dashboard_preview") or [],
            "triggered_sentences": (reality or {}).get("triggered_sentences") or [],
            "plan": plan,
            "open_items": open_tasks,
            "healing_step": _safe(active_healing_step, ""),
        }

    counter = _safe(theme_counter, Counter())
    diaries = _safe(past_diaries, [])
    insights = _safe(recent_insights, [])
    healing_items = _safe(healing_insights, [])
    past_theme_list = _themes(counter)

    latest_insight = ""
    if insights:
        latest_insight = getattr(insights[0], "content", "") or ""
    elif healing_items:
        latest_insight = healing_items[0]

    return {
        "past": {
            "diaries": diaries,
            "insights": insights,
            "healing_insights": healing_items,
            "latest_insight": latest_insight,
            "themes": past_theme_list,
            "theme_triggers": _map_themes_to_triggers(past_theme_list),
            "theme_counts": [
                {"label": label, "count": count}
                for label, count in counter.most_common(5)
            ],
        },
        "present": present(),
        "future": {
            "directions": future_directions(),
            "milestones": milestones(),
            "alignment_trend": alignment_trend(),
        },
        "alignment": alignment_gap(user),
    }


def past_influence(user):
    """For Current Reality: what from the past may be influencing today."""
    today = timezone.localdate()

    def diaries():
        from soullog.models import DailyDiary

        return list(
            DailyDiary.objects.filter(
                user=user, date__lt=today, date__gte=today - timedelta(days=90)
            ).order_by("-date")[:5]
        )

    def themes():
        from soullog.models import DailyDiary

        c = Counter()
        for th in (
            DailyDiary.objects.filter(user=user, date__lt=today)
            .order_by("-date")[:30]
            .values_list("themes", flat=True)
        ):
            c.update(th or [])
        return _themes(c)

    def healing():
        from Core_healing_path.models import HealingLog

        out = []
        for log in HealingLog.objects.filter(user=user).order_by("-created_at")[:5]:
            txt = log.entry or log.understanding or log.limiting_belief
            if txt:
                out.append(txt)
        return out

    theme_list = _safe(themes, [])
    return {
        "diaries": _safe(diaries, []),
        "themes": theme_list,
        "theme_triggers": _map_themes_to_triggers(theme_list),
        "healing_insights": _safe(healing, []),
    }