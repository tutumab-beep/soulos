"""SoulOS Meaning Engine — Phase 2.

Detects changes in MEANING over time, not just word counts.
Maps phrases to larger themes (Resilience, Avoidance, Growth through learning).
Shows evidence. Never diagnoses, coaches, or concludes.

Four cards:
    MEANING SHIFTS       — how descriptions of tension changed
    EMERGING THEMES      — larger themes beneath entries
    CHANGING STORIES     — how the story changed, with sources
    SURPRISING OBSERVATIONS — connections the user may have missed
"""

from datetime import date as dt_date, datetime, timedelta
from collections import Counter, defaultdict

from django.utils import timezone


# ── Meaning signals: phrase -> theme ──────────────────────────────
# Each entry maps a human phrase to a larger theme. No diagnosis.
MEANING_SIGNALS = {
    "Resilience": [
        "i am strong",
        "i handled it",
        "i faced",
        "i spoke despite",
        "i got through",
        "i managed",
        "i coped",
        "i dealt with",
        "i pushed through",
        "i didn't give up",
        "i tried anyway",
    ],
    "Avoidance": [
        "i don't think i can",
        "i'm not ready",
        "i'll avoid",
        "i avoided",
        "i put it off",
        "i'll do it later",
        "i can't face",
        "i'm avoiding",
        "i skipped",
        "i didn't want to",
        "i'll wait",
    ],
    "Growth through learning": [
        "i want to learn",
        "i read more",
        "i studied",
        "i practiced",
        "i'm learning",
        "i learned",
        "i'm getting better",
        "i improved",
        "i figured out",
        "i understand now",
    ],
    "Curiosity": [
        "i wonder",
        "i'm curious",
        "i want to understand",
        "i asked",
        "i explored",
        "i looked into",
        "i want to know",
    ],
    "Responsibility": [
        "i need to",
        "i should",
        "i'm responsible",
        "i committed",
        "i promised",
        "i have to",
        "it's on me",
    ],
    "Consistency": [
        "every day",
        "i keep",
        "i maintained",
        "i stuck with",
        "i showed up",
        "regularly",
        "i continued",
    ],
    "Creativity": [
        "i created",
        "i made",
        "i designed",
        "i wrote",
        "i built",
        "i imagined",
        "i came up with",
    ],
    "Planning": [
        "i plan",
        "i'm planning",
        "i organized",
        "i scheduled",
        "i'll prepare",
        "i set up",
        "i mapped out",
    ],
    "Awareness": [
        "i noticed",
        "i became aware",
        "i realized",
        "i saw",
        "i paid attention",
        "i observed",
    ],
}

# Tension descriptors: how the user describes difficulty
TENSION_WORDS = {
    "overwhelming": ["overwhelming", "too much", "can't handle", "drowning"],
    "draining": ["draining", "exhausting", "tiring", "worn out"],
    "avoid": ["avoid", "avoiding", "run away", "hide"],
    "manageable": ["manageable", "okay", "fine", "can handle", "workable"],
    "face": ["face", "facing", "confront", "deal with", "handle"],
}


def _cutoff(scope):
    """Start-of-window cutoff for a scope (None = all time)."""
    if scope == "all":
        return None
    if scope == "today":
        return timezone.localdate()
    days = {"7d": 7, "14d": 14, "30d": 30, "60d": 60, "90d": 90}.get(scope, 30)
    return timezone.now() - timedelta(days=days)


def _collect(user, scope, modules=None):
    """Return list of (text, created_at) within the given scope.
    If `modules` is given, only collect from those module keys."""
    cutoff = _cutoff(scope)
    items = []
    want = set(modules) if modules else None

    def _in(qs, field_name="created_at", is_date_field=False):
        if cutoff is None:
            return qs
        if is_date_field:
            cutoff_date = cutoff.date() if isinstance(cutoff, datetime) else cutoff
            return qs.filter(**{f"{field_name}__gte": cutoff_date})
        if isinstance(cutoff, dt_date) and not isinstance(cutoff, datetime):
            return qs.filter(**{f"{field_name}__date__gte": cutoff})
        return qs.filter(**{f"{field_name}__gte": cutoff})

    if want is None or "soullog" in want:
        try:
            from soullog.models import SoulLog

            for c in _in(SoulLog.objects.filter(user=user)):
                if (c.content or "").strip():
                    items.append((c.content, c.created_at))
        except Exception:
            pass

    if want is None or "thought_capture" in want:
        try:
            from daily_alignment.models import DailyTask

            for t in _in(DailyTask.objects.filter(daily_plan__user=user)):
                if (t.title or "").strip():
                    items.append((t.title, t.created_at))
        except Exception:
            pass

    if want is None or "daily_alignment" in want:
        try:
            from daily_alignment.models import DailyReflection

            for r in _in(DailyReflection.objects.filter(user=user), field_name="date", is_date_field=True):
                for f in ("wins", "lessons", "gratitude"):
                    v = getattr(r, f, "")
                    if v:
                        items.append((v, r.date))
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
                        items.append((v, h.created_at))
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
                        items.append((v, a.created_at))
        except Exception:
            pass

    return items


def _detect_themes(items):
    """Return theme -> list of (text, date) matches."""
    result = defaultdict(list)
    for text, date in items:
        low = (text or "").lower()
        for theme, phrases in MEANING_SIGNALS.items():
            if any(p in low for p in phrases):
                result[theme].append((text[:120], date))
    return result


def _tension_counts(items):
    """Return descriptor -> count."""
    counts = Counter()
    for text, _date in items:
        low = (text or "").lower()
        for desc, words in TENSION_WORDS.items():
            if any(w in low for w in words):
                counts[desc] += 1
    return counts


def build_meaning(user, scope="30d", modules=None):
    """Build the four meaning cards with evidence.
    `scope` is a scope key (today/7d/14d/30d/60d/90d/all).
    `modules` is a list of module keys to include; None = all."""
    items = _collect(user, scope, modules)
    half = len(items) // 2 if items else 0
    # Split into earlier vs recent halves by position (proxy for time)
    earlier = items[:half]
    recent = items[half:]

    # ── MEANING SHIFTS: how tension descriptions changed ──
    earlier_tension = _tension_counts(earlier)
    recent_tension = _tension_counts(recent)
    shifts = []
    all_desc = set(earlier_tension) | set(recent_tension)
    for desc in all_desc:
        e = earlier_tension.get(desc, 0)
        r = recent_tension.get(desc, 0)
        if e == 0 and r == 0:
            continue
        if r > e:
            shifts.append(
                {
                    "descriptor": desc,
                    "earlier": e,
                    "recent": r,
                    "direction": "increasing",
                }
            )
        elif e > r:
            shifts.append(
                {
                    "descriptor": desc,
                    "earlier": e,
                    "recent": r,
                    "direction": "decreasing",
                }
            )
    shifts.sort(key=lambda x: abs(x["recent"] - x["earlier"]), reverse=True)
    shifts = shifts[:3]

    # ── EMERGING THEMES: larger themes with counts + samples ──
    theme_map = _detect_themes(items)
    emerging = []
    for theme, matches in sorted(
        theme_map.items(), key=lambda x: len(x[1]), reverse=True
    )[:6]:
        if len(matches) < 2:
            continue
        emerging.append(
            {
                "theme": theme,
                "count": len(matches),
                "sample": matches[0][0],
            }
        )

    # ── CHANGING STORIES: how the story changed, with sources ──
    earlier_themes = _detect_themes(earlier)
    recent_themes = _detect_themes(recent)
    changing = []
    all_themes = set(earlier_themes) | set(recent_themes)
    for theme in all_themes:
        e = len(earlier_themes.get(theme, []))
        r = len(recent_themes.get(theme, []))
        if e == 0 and r == 0:
            continue
        if r > e and r >= 2:
            changing.append(
                {
                    "theme": theme,
                    "earlier": e,
                    "recent": r,
                    "sample": recent_themes[theme][0][0],
                }
            )
    changing.sort(key=lambda x: x["recent"] - x["earlier"], reverse=True)
    changing = changing[:3]

    # ── SURPRISING OBSERVATIONS: co-occurrence the user may have missed ──
    pair_counts = Counter()
    for text, _date in items:
        low = (text or "").lower()
        present = [
            t
            for t, phrases in MEANING_SIGNALS.items()
            if any(p in low for p in phrases)
        ]
        for i in range(len(present)):
            for j in range(i + 1, len(present)):
                pair_counts[(present[i], present[j])] += 1
    surprising = [
        {"a": a, "b": b, "count": c}
        for (a, b), c in pair_counts.most_common(3)
        if c >= 2
    ]

    return {
        "shifts": shifts,
        "emerging": emerging,
        "changing": changing,
        "surprising": surprising,
        "total_items": len(items),
        "scope": scope,
    }