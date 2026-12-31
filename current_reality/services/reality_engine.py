import re

"""Current Reality detection engine (V2 + Universal Trigger Bridge).

Universal, lightweight keyword/phrase matching over Thought Capture entries.
No AI, no APIs, no machine learning.
"""

GROWTH_THEMES = {
    "Awareness": [
        "awareness", "aware", "notice", "noticed", "noticing", "observing",
        "observe", "mindful", "watching my thoughts", "conscious", "self-aware",
        "realize", "realized", "caught myself", "paying attention", "tuning in",
    ],
    "Assumptions": [
        "assumption", "assumptions", "assume", "assuming", "presume", "guessing",
        "mind reading", "jumping to conclusions", "probably think", "they think",
        "story in my head", "assuming the worst",
    ],
    "Confidence": [
        "confidence", "confident", "courage", "capable", "speak up",
        "believe in myself", "trust myself", "brave", "bold", "assertive",
        "self-belief", "stood my ground",
    ],
    "Discipline": [
        "discipline", "routine", "consistency", "practice", "showed up",
        "sticking to", "commitment", "habit", "follow through", "kept my word",
        "on track",
    ],
    "Growth": [
        "growth", "growing", "learned", "discovered", "realized", "improve",
        "improving", "progress", "better", "developing", "evolving",
        "breakthrough", "level up", "moved forward",
    ],
    "Curiosity": [
        "curious", "curiosity", "wonder", "wondering", "explore", "exploring",
        "question", "questions", "interested", "open-minded", "investigate",
    ],
    "Learning": [
        "learning", "learn", "study", "studied", "lesson", "lessons",
        "understand", "understanding", "knowledge", "insight", "takeaway",
        "figured out",
    ],
    "Consistency": [
        "consistency", "consistent", "every day", "daily", "regular",
        "showing up", "maintain", "sustained", "rhythm", "steady pace",
    ],
    "Action": [
        "action", "act", "acting", "did", "done", "started", "start",
        "took step", "took a step", "implement", "executed", "build",
        "building", "created", "shipped", "finished", "completed", "moved",
    ],
    "Reflection": [
        "reflection", "reflect", "reflecting", "journal", "journaling",
        "review", "reviewing", "introspect", "self reflection", "looking back",
        "debrief",
    ],
    "Reality Checking": [
        "reality", "evidence", "fact", "facts", "actual", "proof", "verify",
        "check", "checking", "objective", "grounded", "truth",
        "what actually happened",
    ],
    "Communication": [
        "communicate", "communication", "talk", "talking", "conversation",
        "express", "expressing", "listen", "listening", "share", "sharing",
        "honest", "boundaries", "asked for help",
    ],
    "Patience": [
        "patience", "patient", "wait", "waiting", "calm", "steady",
        "slow down", "breath", "breathe", "accepting", "pace myself",
    ],
    "Planning": [
        "plan", "planning", "goal", "goals", "schedule", "organize",
        "prioritize", "strategy", "roadmap", "intention", "prepare",
        "preparing", "next step",
    ],
}

BLOCKER_THEMES = {
    "Avoidance": [
        "avoid", "avoided", "avoiding", "postpone", "postponed", "later",
        "escaping", "ignore", "ignoring", "run away", "putting off",
        "delaying", "dodging",
    ],
    "Fear": [
        "fear", "afraid", "scared", "anxious", "anxiety", "worry", "worried",
        "nervous", "dread", "insecure", "intimidated", "panicking",
    ],
    "Overthinking": [
        "overthinking", "over analyze", "overanalyze", "thinking too much",
        "stuck in my head", "looping thoughts", "cannot stop thinking",
        "mental noise", "spiral", "spiraling", "second-guessing",
        "analysis paralysis",
    ],
    "Self-Doubt": [
        "not good enough", "cannot do it", "can't do it", "what if i fail",
        "not capable", "not ready", "doubt", "doubting", "insecure",
        "imposter", "doubt myself", "inferior", "unworthy", "hesitant", "fraud",
    ],
    "Procrastination": [
        "procrastination", "procrastinate", "procrastinating", "tomorrow",
        "not now", "delayed", "put off", "someday", "stalling",
        "dragging my feet", "waiting for the right time", "can't start",
    ],
    "Excuses": [
        "excuse", "excuses", "no time", "too busy", "if only",
        "it's not my fault", "blame", "because of them",
    ],
    "Negative Thinking": [
        "negative", "pessimistic", "hopeless", "useless", "failure",
        "failing", "bad day", "everything is wrong", "can't win",
    ],
    "Perfectionism": [
        "perfection", "perfectionism", "perfect", "not perfect",
        "all or nothing", "never enough", "flawless",
    ],
    "Distraction": [
        "distraction", "distracted", "scroll", "scrolling", "doomscrolling",
        "phone", "social media", "procrastibaking", "unfocused", "scattered",
        "off track", "sidetracked", "losing focus",
    ],
    "Fatigue & Burnout": [
        "exhausted", "drained", "burned out", "burnout", "depleted",
        "worn out", "running on empty", "no energy", "sleepy", "tired",
    ],
    "Overwhelm": [
        "overwhelmed", "overwhelm", "too much", "drowning", "swamped",
        "pulled in too many directions", "shutdown",
    ],
    "Indecision": [
        "indecisive", "torn", "can't decide", "stuck between", "uncertain",
        "conflicted", "wavering",
    ],
    "Isolation": [
        "lonely", "alone", "isolated", "disconnected", "withdrawn",
        "unheard", "unsupported",
    ],
    "Victim Mindset": [
        "victim", "why me", "unfair", "helpless", "no control",
        "nothing works", "against me",
    ],
    "Resentment": [
        "resentment", "resent", "bitter", "bitterness", "grudge", "angry at",
        "frustrated", "frustration", "annoyed", "irritated", "angry",
        "resentful", "fed up",
    ],
    "Comparison": [
        "comparison", "compare", "comparing", "better than me", "behind",
        "falling behind", "not as good as", "jealous", "envy", "keep up",
        "expectations", "pressure",
    ],
}

# Bridge V2 themes -> universal domain & inner-state triggers
THEME_TO_UNIVERSAL_TRIGGERS = {
    "Awareness": ["Meaning / Insight", "Identity / Self"],
    "Assumptions": ["Meaning / Insight", "Decision / Choice"],
    "Confidence": ["Identity / Self", "Truth / Voice"],
    "Discipline": ["Alignment / Drift", "Work / Career"],
    "Growth": ["Healing / Repair", "Alignment / Drift"],
    "Curiosity": ["Learning", "Meaning / Insight"],
    "Learning": ["Learning", "Meaning / Insight"],
    "Consistency": ["Alignment / Drift", "Health / Body"],
    "Action": ["Decision / Choice", "Work / Career"],
    "Reflection": ["Meaning / Insight", "Dreams / Subconscious"],
    "Reality Checking": ["Truth / Voice", "Decision / Choice"],
    "Communication": ["Relationships", "Truth / Voice", "Boundaries"],
    "Patience": ["Healing / Repair", "Rest / Sleep"],
    "Planning": ["Alignment / Drift", "Decision / Choice"],
    "Avoidance": ["Fear / Anxiety", "Boundaries"],
    "Fear": ["Fear / Anxiety", "Stress / Overwhelm"],
    "Overthinking": ["Stress / Overwhelm", "Decision / Choice"],
    "Self-Doubt": ["Identity / Self", "Fear / Anxiety"],
    "Procrastination": ["Alignment / Drift", "Stress / Overwhelm"],
    "Excuses": ["Boundaries", "Alignment / Drift"],
    "Negative Thinking": ["Fear / Anxiety", "Grief / Loss"],
    "Perfectionism": ["Stress / Overwhelm", "Identity / Self"],
    "Distraction": ["Alignment / Drift", "Stress / Overwhelm"],
    "Fatigue & Burnout": ["Rest / Sleep", "Health / Body", "Stress / Overwhelm"],
    "Overwhelm": ["Stress / Overwhelm", "Fear / Anxiety"],
    "Indecision": ["Decision / Choice", "Alignment / Drift"],
    "Isolation": ["Relationships", "Family", "Grief / Loss"],
    "Victim Mindset": ["Grief / Loss", "Healing / Repair"],
    "Resentment": ["Relationships", "Boundaries", "Healing / Repair"],
    "Comparison": ["Identity / Self", "Finance", "Work / Career"],
}

THEMES = {**GROWTH_THEMES, **BLOCKER_THEMES}
GROWTH_NAMES = list(GROWTH_THEMES.keys())
BLOCKER_NAMES = list(BLOCKER_THEMES.keys())

_PATTERN_CACHE = {}


def _keyword_matches(text, keyword):
    pattern = _PATTERN_CACHE.get(keyword)
    if pattern is None:
        escaped = re.escape(keyword.lower())
        prefix = r"\b" if re.match(r"^\w", keyword) else ""
        suffix = r"\b" if re.match(r"\w$", keyword) else ""
        pattern = re.compile(f"{prefix}{escaped}{suffix}")
        _PATTERN_CACHE[keyword] = pattern
    return bool(pattern.search(text))


def _is_meaningless(text):
    t = (text or "").strip().lower()
    if len(t) < 3:
        return True
    if t in {"test", "test entry", "asdf", "blah", "x", "xx", "xxx", "n/a", "na"}:
        return True
    return False


def _clean(titles):
    return [t for t in titles if not _is_meaningless(t)]


def _strip_metadata(text):
    cleaned = re.sub(
        r"^\s*(time|date)\s*:\s*[^\n]+(\n|$)",
        "",
        str(text or "").strip(),
        flags=re.IGNORECASE,
    )
    return re.sub(r"\s+", " ", cleaned).strip()


def map_themes_to_universal_triggers(themes):
    """Map V2 theme names onto deduplicated universal trigger tags."""
    out = []
    for theme in themes or []:
        for tag in THEME_TO_UNIVERSAL_TRIGGERS.get(theme, []):
            if tag not in out:
                out.append(tag)
    return out


def extract_triggered_sentences(titles, limit=120):
    """Return sentence-level items that match >= 1 V2 theme/universal trigger."""
    items = []
    seen = set()
    for raw in _clean(titles):
        cleaned_full = _strip_metadata(raw)
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", cleaned_full) if len(s.strip()) >= 3]
        for sent in sentences:
            key = sent.lower()
            if key in seen:
                continue
            low = sent.lower()
            matched_themes = []
            for theme, keywords in THEMES.items():
                if any(_keyword_matches(low, kw) for kw in keywords):
                    matched_themes.append(theme)
            triggers = map_themes_to_universal_triggers(matched_themes)
            if not matched_themes and not triggers:
                continue
            seen.add(key)
            items.append({
                "text": sent,
                "themes": matched_themes[:4],
                "triggers": triggers[:4],
                "why": ", ".join((triggers or matched_themes)[:2]),
            })
            if len(items) >= limit:
                return items
    return items


def _count_themes(titles):
    breakdown = {theme: 0 for theme in THEMES}
    evidence = {theme: [] for theme in THEMES}
    for title in titles:
        text = (title or "").lower()
        if not text:
            continue
        for theme, keywords in THEMES.items():
            for keyword in keywords:
                if _keyword_matches(text, keyword):
                    breakdown[theme] += 1
                    if len(evidence[theme]) < 3:
                        evidence[theme].append(title)
                    break
    return breakdown, evidence


def _rank(breakdown, names):
    ranked = sorted(
        ((t, breakdown[t]) for t in names),
        key=lambda item: item[1],
        reverse=True,
    )
    return [(t, c) for t, c in ranked if c > 0]


def _build_summary(dominant, strengths, blockers):
    parts = []
    if dominant:
        parts.append(f"Your recent thoughts suggest a focus on {dominant.lower()}.")
    if strengths:
        label = ", ".join(s.lower() for s in strengths[:3])
        parts.append(f"Strengths such as {label} are emerging.")
    if blockers:
        label = ", ".join(b.lower() for b in blockers[:3])
        parts.append(f"Patterns like {label} may be slowing your growth.")
    if not parts:
        parts.append("Capture more thoughts to reveal your current reality.")
    return " ".join(parts)


def analyze_thoughts(titles):
    """Analyze an iterable of thought strings and return a reality summary."""
    titles = _clean(titles)
    breakdown, evidence = _count_themes(titles)

    growth_ranked = _rank(breakdown, GROWTH_NAMES)
    blocker_ranked = _rank(breakdown, BLOCKER_NAMES)

    dominant_theme = ""
    secondary_theme = ""
    overall = sorted(breakdown.items(), key=lambda item: item[1], reverse=True)
    for theme, count in overall:
        if count > 0 and not dominant_theme:
            dominant_theme = theme
        elif count > 0 and not secondary_theme and theme != dominant_theme:
            secondary_theme = theme
            break

    emerging_strengths = [t for t, _ in growth_ranked[:3]]
    growth_blockers = [t for t, _ in blocker_ranked[:3]]
    universal_triggers = map_themes_to_universal_triggers(
        [dominant_theme, secondary_theme] + emerging_strengths + growth_blockers
    )

    return {
        "dominant_theme": dominant_theme,
        "secondary_theme": secondary_theme,
        "thought_count": len(titles),
        "theme_breakdown": breakdown,
        "evidence": evidence,
        "emerging_strengths": emerging_strengths,
        "growth_blockers": growth_blockers,
        "universal_triggers": universal_triggers,
        "triggered_sentences": extract_triggered_sentences(titles),
        "summary": _build_summary(dominant_theme, emerging_strengths, growth_blockers),
    }


def thoughts_for_mode(user, mode="today", scope=None):
    """Return active Thought Capture titles for the requested scope.

    scope: "today" | "7d" | "30d" | "90d" | "all" (defaults derived from mode).
    today -> same queryset as the Thought Capture UI (today's plan tasks).
    all   -> every Thought Capture entry ever captured by the user.
    """
    from datetime import timedelta

    from django.utils import timezone
    from daily_alignment.models import DailyTask

    if scope is None:
        scope = "all" if mode == "all" else "today"

    if scope == "all":
        qs = DailyTask.objects.filter(daily_plan__user=user)
    elif scope == "today":
        from daily_alignment.views import thought_capture_queryset

        qs = thought_capture_queryset(user)
    else:
        days = {"7d": 7, "30d": 30, "90d": 90}.get(scope, 30)
        cutoff = timezone.now() - timedelta(days=days)
        qs = DailyTask.objects.filter(daily_plan__user=user, created_at__gte=cutoff)

    return _clean([t for t in qs.values_list("title", flat=True) if (t or "").strip()])


def analyze_for_user(user, mode="today", scope=None):
    return analyze_thoughts(thoughts_for_mode(user, mode, scope))


def build_rich_summary(analysis, titles):
    """Produce the SoulOS Intelligence Center summary fields."""
    breakdown = analysis["theme_breakdown"]
    overall = sorted(breakdown.items(), key=lambda item: item[1], reverse=True)
    recurring = [(t, c) for t, c in overall if c > 0]

    recurring_theme = recurring[0][0] if recurring else ""
    recurring_thought = ""
    if recurring:
        evidence = analysis["evidence"].get(recurring_theme, [])
        recurring_thought = evidence[0] if evidence else ""

    emerging_strength = (
        analysis["emerging_strengths"][0] if analysis["emerging_strengths"] else ""
    )
    most_common_challenge = (
        analysis["growth_blockers"][0] if analysis["growth_blockers"] else ""
    )
    most_common_win = emerging_strength
    most_active_focus = recurring_theme

    if most_common_challenge:
        suggested_reflection = f"{most_common_challenge} shows up often."
    elif most_active_focus:
        suggested_reflection = f"{most_active_focus} comes up most."
    else:
        suggested_reflection = "Capture a few more thoughts to see a pattern."

    return {
        "recurring_thought": recurring_thought,
        "recurring_theme": recurring_theme,
        "recurring_pattern": recurring_theme,
        "recurring_assumption": next(
            (t for t, _ in recurring if t == "Assumptions"), ""
        ),
        "recurring_obstacle": most_common_challenge,
        "emerging_strength": emerging_strength,
        "most_active_focus_area": most_active_focus,
        "most_common_challenge": most_common_challenge,
        "most_common_win": most_common_win,
        "suggested_reflection": suggested_reflection,
        "universal_triggers": analysis.get("universal_triggers", []),
        "top_themes": recurring[:5],
    }