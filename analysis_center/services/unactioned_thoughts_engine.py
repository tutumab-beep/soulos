"""SoulOS Unactioned Thoughts Analytics.

Surfaces the thoughts that have been left untouched for 5+ days (the Unactioned
Thoughts area). Derived only from existing DailyTask entries — no new forms, no
extra input. Provides:

    - most repeated unactioned thoughts (phrase-level repeats)
    - most persistent (longest untouched)
    - cross-module unactioned thoughts
    - recurring questions / concerns / purpose themes
    - plain-language insights (e.g. "This thought appeared 12 times",
      "This concern appears across 4 modules",
      "Purpose-related thoughts account for 37% of Unactioned Thoughts")

Reuses the phrase/theme logic from the Interrupting Thoughts engine so the
wording and detection stay consistent across the app.
"""

from collections import Counter

from django.utils import timezone

from .interrupting_thoughts_engine import (
    _group,
    _normalize,
    _signature,
    _theme_entries,
)


UNACTIONED_DAYS = 5


def _unactioned_items(user):
    """Collect unactioned DailyTask entries as {text, module, created_at}.

    Module label comes from the task's own source metadata (original module),
    defaulting to Thought Capture. Never deletes anything.
    """
    from daily_alignment.models import DailyTask

    cutoff = timezone.now() - timezone.timedelta(days=UNACTIONED_DAYS)
    qs = DailyTask.objects.filter(
        daily_plan__user=user,
        completed=False,
        archived=False,
        created_at__lt=cutoff,
    ).select_related("daily_plan")

    items = []
    for t in qs:
        text = (t.title or "").strip()
        if len(text) < 3:
            continue
        module = t.source_module or "Thought Capture"
        items.append({"text": text, "module": module, "created_at": t.created_at})
    return items


def _theme_rollup(items):
    """Group unactioned thoughts by recurring theme (from the analyzer themes)."""
    from .analyzer import _themes

    THEMES, _, _ = _themes()
    buckets = {}
    for it in items:
        low = (it["text"] or "").lower()
        if not low:
            continue
        for theme, kws in THEMES.items():
            if any(kw in low for kw in kws):
                b = buckets.get(theme)
                if b is None:
                    b = {"theme": theme, "count": 0, "modules": set()}
                    buckets[theme] = b
                b["count"] += 1
                b["modules"].add(it["module"])
                break
    return list(buckets.values())


def _purpose_share(items):
    """Share of unactioned thoughts that are purpose / meaning related."""
    purpose_kws = [
        "purpose",
        "meaning",
        "why",
        "direction",
        "future",
        "path",
        "calling",
        "vision",
        "goal",
        "what for",
    ]

    total = len(items)
    if not total:
        return {"count": 0, "total": 0, "percent": 0}
    count = sum(
        1 for it in items if any(kw in (it["text"] or "").lower() for kw in purpose_kws)
    )
    return {
        "count": count,
        "total": total,
        "percent": int(round((count / total) * 100)),
    }


def build_unactioned_analytics(user):
    """Build the Unactioned Thoughts analytics view model."""
    items = _unactioned_items(user)
    groups = _group(items)

    # Phrase-level: thoughts whose wording repeats among the unactioned set.
    repeated_groups = [g for g in groups.values() if g["count"] >= 2]
    most_repeated = []
    for g in sorted(repeated_groups, key=lambda x: x["count"], reverse=True)[:6]:
        most_repeated.append(
            {
                "thought": g["display"],
                "count": g["count"],
                "modules": sorted(g["modules"]),
                "module_count": len(g["modules"]),

            }
        )

    # Most persistent: longest untouched first.
    persistent = []
    for g in sorted(
        groups.values(), key=lambda x: min(x["times"]) if x["times"] else timezone.now()
    )[:6]:
        first = min(g["times"]) if g["times"] else None
        persistent.append(
            {
                "thought": g["display"],
                "count": g["count"],
                "first_seen": first,
                "days": (timezone.now() - first).days if first else 0,
                "modules": sorted(g["modules"]),
                "module_count": len(g["modules"]),
            }
        )

    # Cross-module: thoughts appearing across more than one module.
    cross_module = [
        {
            "thought": g["display"],
            "count": g["count"],
            "modules": sorted(g["modules"]),
            "module_count": len(g["modules"]),
        }
        for g in groups.values()
        if len(g["modules"]) > 1
    ]
    cross_module.sort(key=lambda x: x["module_count"], reverse=True)
    cross_module = cross_module[:6]

    # Theme rollup (recurring concerns).
    theme_rollup = sorted(_theme_rollup(items), key=lambda x: x["count"], reverse=True)[
        :6
    ]
    theme_entries = []
    for t in theme_rollup:
        theme_entries.append(
            {
                "theme": t["theme"],
                "count": t["count"],
                "modules": sorted(t["modules"]),
                "module_count": len(t["modules"]),
            }
        )

    # Recurring questions (unactioned thoughts phrased as questions).
    questions = Counter()
    for it in items:
        text = (it["text"] or "").strip()
        if text.endswith("?") or _normalize(text).split(" ")[0] in {
            "what",
            "why",
            "how",
            "when",
            "who",
            "where",
            "should",
            "can",
            "do",
            "does",
            "is",
            "are",
        }:
            questions[_signature(text)] += 1
    recurring_questions = [
        {"question": q, "count": c} for q, c in questions.most_common(5) if c >= 1
    ]

    purpose = _purpose_share(items)

    # Plain-language insights (evidence only, no judgement).
    insights = []
    if most_repeated:
        top = most_repeated[0]
        insights.append(
            f"“{top['thought'][:60]}” appears {top['count']} times among your unactioned thoughts."
        )
    if cross_module:
        cm = cross_module[0]
        insights.append(
            f"A thought appears across {cm['module_count']} modules ({', '.join(cm['modules'])})."
        )
    if purpose["percent"]:
        insights.append(
            f"Purpose-related thoughts account for {purpose['percent']}% of Unactioned Thoughts."
        )

    return {
        "total_unactioned": len(items),
        "days": UNACTIONED_DAYS,
        "most_repeated": most_repeated,
        "persistent": persistent,
        "cross_module": cross_module,
        "themes": theme_entries,
        "recurring_questions": recurring_questions,
        "purpose": purpose,
        "insights": insights,
    }
