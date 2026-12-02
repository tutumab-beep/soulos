"""SoulOS Universal Awareness Engine.

Six universal human dimensions. Every module contributes signals; this engine
turns those signals into a single, clear answer to "What should I know right now?"

Dimensions:
    ATTENTION  - What keeps appearing?
    MEANING    - What feels significant?
    FRICTION   - What creates resistance?
    DIRECTION  - Where am I moving?
    PATTERNS   - What repeats?
    CHANGE     - What is different?

No AI, no APIs, no ML. Keyword/phrase matching only. Reuses the existing
reality_engine THEMES as a signal source so nothing is lost, but presents the
result in universal, non-clinical language.
"""

from datetime import timedelta

from django.utils import timezone


# ── Universal dimension keyword signals ─────────────────────────────
# Each dimension is detected from simple, human, universal language.
DIMENSION_SIGNALS = {
    "ATTENTION": [
        "keep",
        "keeps",
        "again",
        "repeat",
        "repeating",
        "always",
        "often",
        "notice",
        "noticed",
        "noticing",
        "focus",
        "focused",
        "distracted",
        "distraction",
        "scroll",
        "scrolling",
        "phone",
        "pull",
        "pulled",
        "attention",
        "present",
        "here",
        "now",
    ],
    "MEANING": [
        "matter",
        "matters",
        "meaning",
        "meaningful",
        "important",
        "significant",
        "value",
        "values",
        "care",
        "cares",
        "love",
        "loved",
        "want",
        "wants",
        "hope",
        "hopes",
        "dream",
        "dreams",
        "purpose",
        "why",
        "mattered",
    ],
    "FRICTION": [
        "difficult",
        "hard",
        "stuck",
        "resistance",
        "resist",
        "avoid",
        "avoided",
        "avoiding",
        "fear",
        "afraid",
        "anxious",
        "anxiety",
        "worry",
        "worried",
        "doubt",
        "doubting",
        "tired",
        "tension",
        "stress",
        "stressed",
        "overwhelm",
        "overwhelmed",
        "procrastinat",
        "later",
        "tomorrow",
        "can't",
        "cannot",
        "blocked",
        "blocker",
        "struggle",
        "struggling",
        "frustrat",
    ],
    "DIRECTION": [
        "moving",
        "move",
        "toward",
        "towards",
        "direction",
        "goal",
        "goals",
        "plan",
        "planning",
        "future",
        "next",
        "step",
        "steps",
        "path",
        "aim",
        "intention",
        "intentional",
        "choose",
        "choosing",
        "decision",
        "decide",
    ],
    "PATTERNS": [
        "pattern",
        "patterns",
        "repeat",
        "repeating",
        "recurring",
        "cycle",
        "loop",
        "looping",
        "habit",
        "habits",
        "routine",
        "again",
        "same",
        "similar",
        "whenever",
        "every time",
        "always",
    ],
    "CHANGE": [
        "change",
        "changed",
        "different",
        "shift",
        "shifted",
        "learned",
        "realized",
        "discovered",
        "growth",
        "growing",
        "progress",
        "better",
        "improved",
        "new",
        "now",
        "today",
        "clearer",
        "understand",
    ],
}


def _match_dimension(text, keywords):
    t = (text or "").lower()
    if not t:
        return False
    return any(kw in t for kw in keywords)


def _collect_texts(user, scope="today", modules=None):
    """Gather text signals across modules for the scope. Defensive.

    If `modules` is given (a list of module keys), only those modules are
    collected. None = all modules (default behaviour, used by Current Reality).
    """
    want = set(modules) if modules else None

    texts = []

    if want is None or "thought_capture" in want:
        from daily_alignment.models import DailyTask

        if scope == "all":
            qs = DailyTask.objects.filter(daily_plan__user=user)
        elif scope == "today":
            from daily_alignment.views import thought_capture_queryset

            qs = thought_capture_queryset(user)
        else:
            days = {"7d": 7, "30d": 30, "90d": 90}.get(scope, 30)
            cutoff = timezone.now() - timedelta(days=days)
            qs = DailyTask.objects.filter(daily_plan__user=user, created_at__gte=cutoff)
        texts += [t for t in qs.values_list("title", flat=True) if (t or "").strip()]

    # Enrich with SoulLog (expression) signals — universal, not clinical.
    if want is None or "soullog" in want:
        try:
            from soullog.models import SoulLog

            logs = SoulLog.objects.filter(user=user)
            if scope != "all":
                if scope == "today":
                    logs = logs.filter(created_at__date=timezone.now().date())
                else:
                    days = {"7d": 7, "30d": 30, "90d": 90}.get(scope, 30)
                    cutoff = timezone.now() - timedelta(days=days)
                    logs = logs.filter(created_at__gte=cutoff)
            texts += [
                c for c in logs.values_list("content", flat=True) if (c or "").strip()
            ]
        except Exception:
            pass

    return texts


def _clean(texts):
    out = []
    for t in texts:
        t = (t or "").strip()
        if len(t) < 3:
            continue
        if t.lower() in {"test", "asdf", "blah", "x", "xx", "n/a", "na"}:
            continue
        out.append(t)
    return out


def analyze_dimensions(user, scope="today", modules=None):
    """Return the six universal dimensions with evidence.

    Each dimension: {value: str, evidence: [str], count: int}
    One insight appears once. No dimension repeats another.
    `modules` optionally restricts collection to the given module keys.
    """
    texts = _clean(_collect_texts(user, scope, modules))

    result = {}
    for dim, keywords in DIMENSION_SIGNALS.items():
        evidence = []
        for t in texts:
            if _match_dimension(t, keywords) and t not in evidence:
                evidence.append(t)
            if len(evidence) >= 3:
                break
        result[dim] = {
            "value": evidence[0] if evidence else "",
            "evidence": evidence,
            "count": len(evidence),
        }
    return result


def _first(dims, key):
    return dims.get(key, {}).get("value", "")


def build_reality(user, scope="today", modules=None):
    """Build the Current Reality answer: six dimensions + insight + focus.

    Returns a dict ready for the template. Concise, useful, universal.
    `modules` optionally restricts the analysis to the given module keys.
    """
    dims = analyze_dimensions(user, scope, modules)

    attention = _first(dims, "ATTENTION")
    meaning = _first(dims, "MEANING")
    friction = _first(dims, "FRICTION")
    direction = _first(dims, "DIRECTION")
    patterns = _first(dims, "PATTERNS")
    change = _first(dims, "CHANGE")

    # Recent Insight: the most meaningful recent signal (meaning > change > attention)
    recent_insight = meaning or change or attention or ""

    # Suggested Focus: one clear, neutral next step.
    if friction:
        suggested_focus = f"Something difficult keeps showing up: {friction[:80]}"
    elif direction:
        suggested_focus = f"You keep pointing toward: {direction[:80]}"
    elif patterns:
        suggested_focus = f"A pattern keeps repeating: {patterns[:80]}"
    elif meaning:
        suggested_focus = f"What feels important keeps coming up: {meaning[:80]}"
    else:
        suggested_focus = "Capture a thought or two to see what is on your mind."

    return {
        "attention": attention,
        "meaning": meaning,
        "friction": friction,
        "direction": direction,
        "patterns": patterns,
        "change": change,
        "recent_insight": recent_insight,
        "suggested_focus": suggested_focus,
        "dimensions": dims,
        "text_count": len(_collect_texts(user, scope, modules)),
    }
