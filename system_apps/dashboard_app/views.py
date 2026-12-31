import re

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone


def _safe(fn, default):
    try:
        return fn()
    except Exception:
        return default


def _clean_preview_text(text, max_sentences=3, max_chars=240):
    """Strip leading metadata lines and return up to 3 calm sentences."""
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


def _cap_preview_sentences(items, max_total_sentences=3):
    """Ensure Dashboard Current Reality preview never exceeds 3 sentences total."""
    capped = []
    used_sentences = 0
    for item in items or []:
        if used_sentences >= max_total_sentences:
            break
        raw_text = _clean_preview_text(item.get("text") or "", max_sentences=3, max_chars=260)
        if not raw_text:
            continue
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", raw_text) if s.strip()]
        remaining = max_total_sentences - used_sentences
        take = sents[:remaining]
        if not take:
            continue
        used_sentences += len(take)
        entry = dict(item)
        entry["text"] = " ".join(take).strip()
        capped.append(entry)
    return capped


def _build_reality_preview(reality):
    reality = reality or {}
    dims = reality.get("dimensions") or {}

    raw_preview = reality.get("dashboard_preview") or []
    preview_items = _cap_preview_sentences(raw_preview, max_total_sentences=3)

    # Fallback if an older/stubbed reality dict is passed without dashboard_preview.
    if not preview_items:
        fallback_lanes = [
            ("ATTENTION", "attention", "Awareness"),
            ("FRICTION", "friction", "Resistance"),
            ("DIRECTION", "direction", "Agency"),
        ]
        built = []
        for dim_key, field_key, fallback_tag in fallback_lanes:
            text = _clean_preview_text(reality.get(field_key), max_sentences=1, max_chars=180)
            if not text:
                continue
            dim_meta = dims.get(dim_key) or {}
            built.append({
                "lane": dim_key,
                "text": text,
                "triggers": dim_meta.get("triggers") or [fallback_tag],
                "why": dim_meta.get("why") or f"{fallback_tag} signal",
                "source_module": "current_reality",
                "source_label": f"Current Reality · {fallback_tag}",
                "entry_url": "/current-reality/",
                "is_fallback": bool(dim_meta.get("is_fallback")),
            })
        preview_items = _cap_preview_sentences(built, max_total_sentences=3)

    attention_dim = dims.get("ATTENTION") or {}
    friction_dim = dims.get("FRICTION") or {}
    direction_dim = dims.get("DIRECTION") or {}

    return {
        "items": preview_items,
        "sentence_count": sum(
            len([s for s in re.split(r"(?<=[.!?])\s+", (it.get("text") or "").strip()) if s.strip()])
            for it in preview_items
        ),
        "attention": _clean_preview_text(reality.get("attention"), max_sentences=3, max_chars=220),
        "attention_triggers": attention_dim.get("triggers") or [],
        "attention_why": attention_dim.get("why") or "",
        "friction": _clean_preview_text(reality.get("friction"), max_sentences=3, max_chars=180),
        "friction_triggers": friction_dim.get("triggers") or [],
        "friction_why": friction_dim.get("why") or "",
        "direction": _clean_preview_text(reality.get("direction"), max_sentences=3, max_chars=180),
        "direction_triggers": direction_dim.get("triggers") or [],
        "direction_why": direction_dim.get("why") or "",
        "suggested_focus": _clean_preview_text(
            reality.get("suggested_focus"), max_sentences=1, max_chars=160
        ),
    }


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
    attention = _clean_preview_text((reality or {}).get("attention"), max_sentences=3, max_chars=220)
    friction = _clean_preview_text((reality or {}).get("friction"), max_sentences=3, max_chars=180)
    recent_insight = _clean_preview_text((reality or {}).get("recent_insight"), max_sentences=2, max_chars=180)
    suggested_focus = _clean_preview_text(
        (reality or {}).get("suggested_focus"), max_sentences=1, max_chars=160
    )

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
        "dimensions": {},
        "dashboard_preview": [],
    }

    context = {
        "reality": reality,
        "reality_preview": _build_reality_preview(reality),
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
    context["reality_preview"] = _build_reality_preview(context["reality"])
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