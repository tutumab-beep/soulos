"""SoulOS Visibility Engine — Phase 1 MVP.

Shows what is repeatedly happening. No AI, no advice, no diagnosis, no scores.
Every insight carries evidence. Language describes, never concludes.

Five cards:
    1. WHAT KEEPS SHOWING UP?   — most recurring themes
    2. WHAT KEEPS RETURNING?    — recurrence counts
    3. WHAT IS CONNECTED?       — themes that co-occur
    4. WHAT IS CHANGING?        — last 30d vs previous 30d
    5. WHAT SUPPORTS THIS?      — evidence counts per module
Optional:
    BLIND SPOTS — only when evidence exists
"""

from datetime import timedelta
from collections import Counter, defaultdict

from django.utils import timezone


# Reuse the existing theme keyword map so there is one source of truth.
def _themes():
    from current_reality.services.reality_engine import THEMES

    return THEMES


def _cutoff(scope):
    """Return the start-of-window cutoff for a scope.

    - 'all'   -> None (no lower bound; all time)
    - 'today' -> today's calendar date (date >= today)
    - '7d'/'30d'/'90d' -> now - N days (datetime)
    """
    if scope == "all":
        return None
    if scope == "today":
        return timezone.now().date()
    days = {"7d": 7, "30d": 30, "90d": 90}.get(scope, 30)
    return timezone.now() - timedelta(days=days)


def _prev_cutoff(scope):
    """Return the start of the PREVIOUS window of equal length, or None."""
    if scope == "all":
        return None
    if scope == "today":
        return timezone.now().date() - timedelta(days=1)
    days = {"7d": 7, "30d": 30, "90d": 90}.get(scope, 30)
    return timezone.now() - timedelta(days=days * 2)


def _filter_range(qs, start, end, date_field="created_at"):
    """Filter a queryset to start <= date < end (either bound may be None)."""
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


def _collect_range(user, modules, start, end):
    """Return list of (text, module) tuples with start <= created_at < end.
    If `modules` is given, only collect from those module keys."""
    items = []
    want = set(modules) if modules else None

    def _in(qs, date_field="created_at"):
        return _filter_range(qs, start, end, date_field)

    if want is None or "soullog" in want:
        try:
            from soullog.models import SoulLog

            for c in _in(SoulLog.objects.filter(user=user)).values_list(
                "content", flat=True
            ):
                if (c or "").strip():
                    items.append((c, "SoulLog"))
        except Exception:
            pass

    if want is None or "thought_capture" in want:
        try:
            from daily_alignment.models import DailyTask

            for t in _in(DailyTask.objects.filter(daily_plan__user=user)).values_list(
                "title", flat=True
            ):
                if (t or "").strip():
                    items.append((t, "Thought Capture"))
        except Exception:
            pass

    if want is None or "daily_alignment" in want:
        try:
            from daily_alignment.models import DailyReflection

            for r in _in(DailyReflection.objects.filter(user=user)):
                for f in ("wins", "lessons", "gratitude"):
                    v = getattr(r, f, "")
                    if v:
                        items.append((v, "Daily Alignment"))
        except Exception:
            pass

    if want is None or "core_healing_path" in want:
        try:
            from Core_healing_path.models import HealingLog

            for h in _in(HealingLog.objects.filter(user=user)):
                for f in (
                    "entry",
                    "trigger",
                    "limiting_belief",
                    "understanding",
                    "clarity_statement",
                ):
                    v = getattr(h, f, "")
                    if v:
                        items.append((v, "Core Healing"))
        except Exception:
            pass

    if want is None or "soul_anticipate" in want:
        try:
            from soul_anticipate.models import Anticipation

            for a in _in(Anticipation.objects.filter(user=user)):
                for f in (
                    "title",
                    "predicted_obstacle",
                    "predicted_thought",
                    "planned_response",
                ):
                    v = getattr(a, f, "")
                    if v:
                        items.append((v, "Soul Anticipate"))
        except Exception:
            pass

    return items


def _collect(user, scope, modules=None):
    """Current-window items for the given scope."""
    return _collect_range(user, modules, _cutoff(scope), None)


def _theme_counts(items):
    """Return Counter of theme -> count, and theme -> sample texts."""
    THEMES = _themes()
    counts = Counter()
    samples = defaultdict(list)
    for text, _module in items:
        low = (text or "").lower()
        if not low:
            continue
        for theme, keywords in THEMES.items():
            if any(kw in low for kw in keywords):
                counts[theme] += 1
                if len(samples[theme]) < 3:
                    samples[theme].append(text[:120])
                break
    return counts, samples


def _module_counts(items):
    c = Counter()
    for _text, module in items:
        c[module] += 1
    return c


def build_visibility(user, scope="30d", modules=None):
    """Build the five visibility cards + optional blind spots.
    `scope` is a scope key (today/7d/30d/90d/all).
    `modules` is a list of module keys to include; None = all."""
    items = _collect(user, scope, modules)
    counts, samples = _theme_counts(items)
    module_counts = _module_counts(items)

    # 1. WHAT KEEPS SHOWING UP?
    top_themes = counts.most_common(5)
    showing_up = [
        {"theme": t, "count": c, "sample": samples[t][0] if samples[t] else ""}
        for t, c in top_themes
    ]

    # 2. WHAT KEEPS RETURNING?
    returning = [{"theme": t, "count": c} for t, c in top_themes if c >= 3]

    # 3. WHAT IS CONNECTED?
    # Find themes that co-occur in the same text item.
    THEMES = _themes()
    pair_counts = Counter()
    for text, _module in items:
        low = (text or "").lower()
        present = [t for t, kws in THEMES.items() if any(kw in low for kw in kws)]
        for i in range(len(present)):
            for j in range(i + 1, len(present)):
                pair_counts[(present[i], present[j])] += 1
    connected = [
        {"a": a, "b": b, "count": c}
        for (a, b), c in pair_counts.most_common(3)
        if c >= 2
    ]

    # 4. WHAT IS CHANGING? (current window vs previous window of equal length)
    change = []
    if scope != "all":
        prev_items = _collect_range(user, modules, _prev_cutoff(scope), _cutoff(scope))
        prev_counts, _ = _theme_counts(prev_items)
        all_themes = set(counts) | set(prev_counts)
        for t in all_themes:
            now_c = counts.get(t, 0)
            prev_c = prev_counts.get(t, 0)
            if now_c == 0 and prev_c == 0:
                continue
            direction = (
                "increased"
                if now_c > prev_c
                else "decreased"
                if now_c < prev_c
                else "steady"
            )
            change.append(
                {"theme": t, "now": now_c, "previous": prev_c, "direction": direction}
            )
        change.sort(key=lambda x: abs(x["now"] - x["previous"]), reverse=True)
        change = change[:4]

    # 5. WHAT SUPPORTS THIS?
    evidence = [{"module": m, "count": c} for m, c in module_counts.most_common()]

    # BLIND SPOTS — only when evidence exists
    blind_spots = []
    # Goals created vs completions reviewed (Daily Alignment tasks vs reflections)
    task_count = module_counts.get("Thought Capture", 0)
    reflection_count = module_counts.get("Daily Alignment", 0)
    if task_count >= 5 and reflection_count == 0:
        blind_spots.append(
            f"Entries suggest {task_count} tasks captured but no reflections recorded."
        )
    # Communication theme present but no "win" reflections
    comm_count = counts.get("Communication", 0)
    if comm_count >= 3 and reflection_count == 0:
        blind_spots.append(
            f"Communication appears {comm_count} times, but no reflections on what worked."
        )

    return {
        "showing_up": showing_up,
        "returning": returning,
        "connected": connected,
        "changing": change,
        "evidence": evidence,
        "blind_spots": blind_spots,
        "total_items": len(items),
        "scope": scope,
    }
