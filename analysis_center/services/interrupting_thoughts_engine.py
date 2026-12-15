"""SoulOS Interrupting Thoughts Engine.

Discovers thoughts that repeatedly return and interrupt attention — derived
ONLY from existing entries. No new forms, no extra user input, no diagnosis.

An Interrupting Thought is a thought that keeps coming back regardless of the
current activity. This engine groups existing short thoughts by their normalized
wording, counts how often each returns, notes which modules it appears across,
estimates a trend — all from evidence in the user's own words.

Data sources (read-only):
    Thought Capture, SoulLog, Current Reality (via Thought Capture),
    Core Healing Path, Daily Alignment, Awareness Recall, Soul Anticipate.
"""

import re
from collections import defaultdict
from datetime import timedelta

from django.utils import timezone


# ── Scope handling (calendar-accurate; 'all' = no lower bound) ──────
def _cutoff(scope):
    if scope == "all":
        return None
    if scope == "today":
        return timezone.now().date()
    days = {"7d": 7, "30d": 30, "90d": 90}.get(scope, 30)
    return timezone.now() - timedelta(days=days)


def _prev_cutoff(scope):
    if scope == "all":
        return None
    if scope == "today":
        return timezone.now().date() - timedelta(days=1)
    days = {"7d": 7, "30d": 30, "90d": 90}.get(scope, 30)
    return timezone.now() - timedelta(days=days * 2)


def _filter(qs, start, end, date_field="created_at"):
    if start is not None:
        if isinstance(start, timezone.datetime):
            qs = qs.filter(**{f"{date_field}__gte": start})
        else:
            qs = qs.filter(**{f"{date_field}__date__gte": start})
    if end is not None:
        if isinstance(end, timezone.datetime):
            qs = qs.filter(**{f"{date_field}__lt": end})
        else:
            qs = qs.filter(**{f"{date_field}__date__lt": end})
    return qs


# ── Collection: (text, module, created_at) ──────────────────────────
def _collect(user, modules, start, end):
    items = []
    want = set(modules) if modules else None

    def _add(text, module, dt):
        t = (text or "").strip()
        if len(t) < 3:
            return
        if t.lower() in {"test", "asdf", "blah", "x", "xx", "n/a", "na"}:
            return
        items.append({"text": t, "module": module, "created_at": dt})

    if want is None or "soullog" in want:
        try:
            from soullog.models import SoulLog

            for c in _filter(SoulLog.objects.filter(user=user), start, end):
                _add(c.content, "SoulLog", c.created_at)
        except Exception:
            pass

    if want is None or "thought_capture" in want:
        try:
            from daily_alignment.models import DailyTask

            for t in _filter(
                DailyTask.objects.filter(daily_plan__user=user), start, end
            ):
                _add(t.title, "Thought Capture", t.created_at)
        except Exception:
            pass

    if want is None or "daily_alignment" in want:
        try:
            from daily_alignment.models import DailyReflection

            for r in _filter(DailyReflection.objects.filter(user=user), start, end):
                for f in ("wins", "lessons", "gratitude"):
                    _add(getattr(r, f, ""), "Daily Alignment", r.created_at)
        except Exception:
            pass

    if want is None or "core_healing_path" in want:
        try:
            from Core_healing_path.models import HealingLog

            for h in _filter(HealingLog.objects.filter(user=user), start, end):
                for f in (
                    "entry",
                    "trigger",
                    "limiting_belief",
                    "understanding",
                    "clarity_statement",
                ):
                    _add(getattr(h, f, ""), "Core Healing", h.created_at)
        except Exception:
            pass

    if want is None or "soul_anticipate" in want:
        try:
            from soul_anticipate.models import Anticipation

            for a in _filter(Anticipation.objects.filter(user=user), start, end):
                for f in (
                    "title",
                    "predicted_obstacle",
                    "predicted_thought",
                    "planned_response",
                ):
                    _add(getattr(a, f, ""), "Soul Anticipate", a.created_at)
        except Exception:
            pass

    if want is None or "awareness_recall" in want:
        try:
            from awareness_recall.models import AwarenessRecall

            for r in _filter(AwarenessRecall.objects.filter(user=user), start, end):
                for f in ("original_intention", "interruption_notes", "next_action"):
                    _add(getattr(r, f, ""), "Awareness Recall", r.created_at)
        except Exception:
            pass

    return items


# ── Normalization / grouping ────────────────────────────────────────
_PUNCT = re.compile(r"[^\w\s]")
_WS = re.compile(r"\s+")


def _normalize(text):
    t = _PUNCT.sub(" ", (text or "").lower())
    return _WS.sub(" ", t).strip()


def _signature(text):
    """Group key: full normalized text for short thoughts, else first 8 words."""
    norm = _normalize(text)
    if not norm:
        return ""
    words = norm.split()
    if len(norm) <= 140:
        return norm
    return " ".join(words[:8])


def _group(items):
    """Return {sig -> {display, count, modules:set, times:[dt]}}."""
    groups = {}
    for it in items:
        sig = _signature(it["text"])
        if not sig:
            continue
        g = groups.get(sig)
        if g is None:
            g = {
                "display": it["text"],
                "count": 0,
                "modules": set(),
                "times": [],
            }
            groups[sig] = g
        g["count"] += 1
        g["modules"].add(it["module"])
        g["times"].append(it["created_at"])
    return groups





# ── Trend ───────────────────────────────────────────────────────────
def _trend(times):
    if not times:
        return "stable"
    times = sorted(times)
    mid = len(times) // 2
    earlier = times[:mid]
    recent = times[mid:]
    if not earlier:
        return "newly emerging"
    if len(recent) > len(earlier):
        return "increasing"
    if len(recent) < len(earlier):
        return "decreasing"
    return "stable"


def _finalize(group, scope):
    return {
        "thought": group["display"],
        "count": group["count"],
        "modules": sorted(group["modules"]),
        "module_count": len(group["modules"]),
        "trend": _trend(group["times"]),

        "first_seen": min(group["times"]) if group["times"] else None,
        "last_seen": max(group["times"]) if group["times"] else None,
    }


def _theme_entries(items, scope):
    """Recurring concerns grouped by theme (not exact wording)."""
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
                    b = {
                        "display": theme,
                        "count": 0,
                        "modules": set(),
                        "times": [],
                    }
                    buckets[theme] = b
                b["count"] += 1
                b["modules"].add(it["module"])
                b["times"].append(it["created_at"])
                break
    entries = []
    for b in buckets.values():
        if b["count"] < 3:
            continue
        entry = _finalize(b, scope)

        entries.append(entry)
    return entries


def build_interrupting_thoughts(user, scope="30d", modules=None):
    """Discover repeated interrupting thoughts within scope + modules.

    Detects both repeated wordings (phrases) and recurring concerns (themes),
    derived only from existing entries. Observations only — no diagnosis.
    """
    start = _cutoff(scope)
    items = _collect(user, modules, start, None)
    groups = _group(items)

    # Phrase-level: only repeated wordings (count >= 2) qualify.
    interrupting = [g for g in groups.values() if g["count"] >= 2]
    phrase_entries = [_finalize(g, scope) for g in interrupting]

    # Theme-level: recurring concerns even when wording differs.
    theme_entries = _theme_entries(items, scope)

    # Merge and rank by frequency.
    most_frequent = sorted(
        phrase_entries + theme_entries, key=lambda x: x["count"], reverse=True
    )[:6]

    emerging = [
        e
        for e in (phrase_entries + theme_entries)
        if e["trend"] in ("increasing", "newly emerging")
    ]
    emerging.sort(key=lambda x: x["count"], reverse=True)
    emerging = emerging[:5]

    # Resolved: repeated in the previous window but absent in the current one.
    resolved = []
    if scope != "all":
        prev_items = _collect(user, modules, _prev_cutoff(scope), start)
        prev_groups = _group(prev_items)
        current_sigs = set(groups.keys())
        resolved_groups = [
            g
            for sig, g in prev_groups.items()
            if g["count"] >= 2 and sig not in current_sigs
        ]
        resolved = [_finalize(g, scope) for g in resolved_groups[:5]]

    total_repeats = sum(g["count"] for g in interrupting)

    return {
        "most_frequent": most_frequent,
        "emerging": emerging,
        "resolved": resolved,
        "total_interrupting": len(most_frequent),
        "total_repeats": total_repeats,
        "total_thoughts": len(items),
        "scope": scope,
    }
