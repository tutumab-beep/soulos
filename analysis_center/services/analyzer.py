"""SoulOS Analysis Center — universal, dependency-free intelligence.

Analyzes user activity across modules using keyword/phrase matching
(reuses current_reality.reality_engine THEMES). No AI, no APIs, no ML.
"""

from datetime import timedelta

from django.db.models import Max, Min
from django.utils import timezone


MODULES = [
    ("all", "Entire SoulOS"),
    ("soullog", "SoulLog"),
    ("thought_capture", "Thought Capture"),
    ("daily_alignment", "Daily Alignment"),
    ("soul_navigation", "Soul Navigation"),
    ("core_healing_path", "Core Healing Path"),
    ("soul_anticipate", "Soul Anticipate"),
    ("soul_reflection", "Soul Reflection"),
]

SCOPES = [
    ("today", "Today"),
    ("7d", "Last 7 Days"),
    ("14d", "Last 14 Days"),
    ("30d", "Last 30 Days"),
    ("60d", "Last 60 Days"),
    ("90d", "Last 90 Days"),
    ("all", "All Time"),
]


def _themes():
    from current_reality.services.reality_engine import (
        THEMES,
        GROWTH_NAMES,
        BLOCKER_NAMES,
    )

    return THEMES, GROWTH_NAMES, BLOCKER_NAMES


def _cutoff(scope):
    if scope == "all":
        return None
    if scope == "today":
        return timezone.localdate()
    days = {"7d": 7, "14d": 14, "30d": 30, "60d": 60, "90d": 90}.get(scope, 30)
    return timezone.now() - timedelta(days=days)


def scope_debug(user, modules, scope="30d"):
    """Temporary verification helper: total entries + oldest/newest date
    within the selected scope across the selected modules. Not used for
    analytics calculations — display only."""
    cutoff = _cutoff(scope)
    module_list = [m for m in (modules or []) if m and m != "all"]
    total = 0
    oldest = None
    newest = None

    def _apply(qs, date_field="created_at"):
        if cutoff is None:
            return qs
        if isinstance(cutoff, timezone.datetime):
            return qs.filter(**{f"{date_field}__gte": cutoff})
        return qs.filter(**{f"{date_field}__date__gte": cutoff})

    def _track(dt):
        nonlocal oldest, newest
        if dt is None:
            return
        if oldest is None or dt < oldest:
            oldest = dt
        if newest is None or dt > newest:
            newest = dt

    def _run(label, fn):
        nonlocal total
        try:
            qs, date_field = fn()
            qs = _apply(qs, date_field)
            total += qs.count()
            agg = qs.aggregate(mn=Min(date_field), mx=Max(date_field))
            _track(agg["mn"])
            _track(agg["mx"])
        except Exception:
            pass

    if "soullog" in module_list:
        from soullog.models import SoulLog

        _run("soullog", lambda: (SoulLog.objects.filter(user=user), "created_at"))
    if "thought_capture" in module_list:
        from daily_alignment.models import DailyTask

        _run(
            "thought_capture",
            lambda: (DailyTask.objects.filter(daily_plan__user=user), "created_at"),
        )
    if "daily_alignment" in module_list:
        from daily_alignment.models import DailyReflection

        _run(
            "daily_alignment",
            lambda: (DailyReflection.objects.filter(user=user), "created_at"),
        )
    if "core_healing_path" in module_list:
        from Core_healing_path.models import HealingLog

        _run(
            "core_healing_path",
            lambda: (HealingLog.objects.filter(user=user), "created_at"),
        )
    if "soul_anticipate" in module_list:
        from soul_anticipate.models import Anticipation

        _run(
            "soul_anticipate",
            lambda: (Anticipation.objects.filter(user=user), "created_at"),
        )
    if "soul_reflection" in module_list:
        from soul_reflection.models import Reflection

        _run(
            "soul_reflection",
            lambda: (Reflection.objects.filter(user=user), "updated_at"),
        )

    return {
        "total": total,
        "oldest": oldest,
        "newest": newest,
        "scope": scope,
    }


def _match(titles):
    """Return (breakdown, evidence) theme counts over an iterable of titles."""
    from current_reality.services.reality_engine import _keyword_matches

    THEMES, _, _ = _themes()
    breakdown = {t: 0 for t in THEMES}
    evidence = {t: [] for t in THEMES}
    for title in titles:
        text = (title or "").lower()
        if not text:
            continue
        for theme, keywords in THEMES.items():
            for kw in keywords:
                if _keyword_matches(text, kw):
                    breakdown[theme] += 1
                    if len(evidence[theme]) < 3:
                        evidence[theme].append(title)
                    break
    return breakdown, evidence


def _rank(breakdown, names):
    ranked = sorted(
        ((t, breakdown[t]) for t in names), key=lambda i: i[1], reverse=True
    )
    return [(t, c) for t, c in ranked if c > 0]


def _collect_texts(user, module, scope):
    """Gather raw text/title lists for the given module + scope. Defensive."""
    texts = []
    cutoff = _cutoff(scope)

    def _in_scope(qs, date_field="created_at"):
        if cutoff is None:
            return qs
        if isinstance(cutoff, timezone.datetime):
            return qs.filter(**{f"{date_field}__gte": cutoff})
        return qs.filter(**{f"{date_field}__date__gte": cutoff})

    try:
        if module in ("all", "soullog"):
            from soullog.models import SoulLog

            texts += list(
                _in_scope(SoulLog.objects.filter(user=user)).values_list(
                    "content", flat=True
                )
            )
    except Exception:
        pass

    try:
        if module in ("all", "thought_capture"):
            from daily_alignment.models import DailyTask

            qs = DailyTask.objects.filter(daily_plan__user=user)
            texts += list(_in_scope(qs).values_list("title", flat=True))
    except Exception:
        pass

    try:
        if module in ("all", "daily_alignment"):
            from daily_alignment.models import DailyReflection

            qs = DailyReflection.objects.filter(user=user)
            for r in _in_scope(qs):
                for f in ("wins", "lessons", "gratitude"):
                    val = getattr(r, f, "")
                    if val:
                        texts.append(val)
    except Exception:
        pass

    try:
        if module in ("all", "soul_navigation"):
            from soul_navigation.models import NavigationSession

            qs = NavigationSession.objects.filter(user=user)
            for s in _in_scope(qs):
                for f in (
                    "current_state",
                    "dominant_thoughts",
                    "helpful_thoughts",
                    "reframe",
                ):
                    val = getattr(s, f, "")
                    if val:
                        texts.append(val)
    except Exception:
        pass

    try:
        if module in ("all", "core_healing_path"):
            from Core_healing_path.models import HealingLog

            qs = HealingLog.objects.filter(user=user)
            for h in _in_scope(qs):
                for f in (
                    "entry",
                    "trigger",
                    "limiting_belief",
                    "understanding",
                    "clarity_statement",
                ):
                    val = getattr(h, f, "")
                    if val:
                        texts.append(val)
    except Exception:
        pass

    try:
        if module in ("all", "soul_anticipate"):
            from soul_anticipate.models import Anticipation

            qs = Anticipation.objects.filter(user=user)
            for a in _in_scope(qs):
                for f in (
                    "title",
                    "predicted_obstacle",
                    "predicted_thought",
                    "planned_response",
                ):
                    val = getattr(a, f, "")
                    if val:
                        texts.append(val)
    except Exception:
        pass

    try:
        if module in ("all", "soul_reflection"):
            from soul_reflection.models import Dream, Insight, Reflection

            for r in _in_scope(Reflection.objects.filter(user=user), "updated_at"):
                if r.prompt:
                    texts.append(r.prompt)
                for ans in r.answers.all():
                    for val in (ans.answer, ans.evidence):
                        if val:
                            texts.append(val)

            for i in _in_scope(Insight.objects.filter(user=user), "created_at"):
                if i.content:
                    texts.append(i.content)

            for d in _in_scope(Dream.objects.filter(user=user), "created_at"):
                for val in (
                    d.title,
                    d.narrative,
                    d.feelings_on_waking,
                    d.waking_experience,
                ):
                    if val:
                        texts.append(val)
    except Exception:
        pass

    return [t for t in texts if (t or "").strip()]


def _counts(user, module, scope):
    """Numeric activity counts per module for the scope."""
    cutoff = _cutoff(scope)
    out = {}

    def _c(label, fn):
        try:
            out[label] = fn()
        except Exception:
            out[label] = 0

    if module in ("all", "thought_capture"):
        from daily_alignment.models import DailyTask

        qs = DailyTask.objects.filter(daily_plan__user=user)
        if cutoff is not None:
            qs = (
                qs.filter(created_at__date__gte=cutoff)
                if not isinstance(cutoff, timezone.datetime)
                else qs.filter(created_at__gte=cutoff)
            )
        _c("thoughts", lambda: qs.count())
    if module in ("all", "core_healing_path"):
        from Core_healing_path.models import HealingLog

        qs = HealingLog.objects.filter(user=user)
        if cutoff is not None:
            qs = (
                qs.filter(created_at__date__gte=cutoff)
                if not isinstance(cutoff, timezone.datetime)
                else qs.filter(created_at__gte=cutoff)
            )
        _c("healing_sessions", lambda: qs.count())
    if module in ("all", "soul_anticipate"):
        from soul_anticipate.models import Anticipation

        qs = Anticipation.objects.filter(user=user)
        _c("active_anticipations", lambda: qs.filter(status="waiting").count())
    if module in ("all", "soul_navigation"):
        from soul_navigation.models import NavigationSession

        qs = NavigationSession.objects.filter(user=user)
        if cutoff is not None:
            qs = (
                qs.filter(created_at__date__gte=cutoff)
                if not isinstance(cutoff, timezone.datetime)
                else qs.filter(created_at__gte=cutoff)
            )
        _c("navigation_sessions", lambda: qs.count())
    if module in ("all", "soul_reflection"):
        from soul_reflection.models import Dream, Insight, Reflection

        r_qs = Reflection.objects.filter(user=user)
        i_qs = Insight.objects.filter(user=user)
        d_qs = Dream.objects.filter(user=user)
        if cutoff is not None:
            if not isinstance(cutoff, timezone.datetime):
                r_qs = r_qs.filter(updated_at__date__gte=cutoff)
                i_qs = i_qs.filter(created_at__date__gte=cutoff)
                d_qs = d_qs.filter(created_at__date__gte=cutoff)
            else:
                r_qs = r_qs.filter(updated_at__gte=cutoff)
                i_qs = i_qs.filter(created_at__gte=cutoff)
                d_qs = d_qs.filter(created_at__gte=cutoff)
        _c("reflections", lambda: r_qs.count())
        _c("reflection_insights", lambda: i_qs.count())
        _c("dreams", lambda: d_qs.count())
    return out


def analyze(user, module="all", scope="30d"):
    """Return a structured analysis dict for the module + scope."""
    THEMES, GROWTH_NAMES, BLOCKER_NAMES = _themes()
    texts = _collect_texts(user, module, scope)
    breakdown, evidence = _match(texts)
    growth = _rank(breakdown, GROWTH_NAMES)
    blockers = _rank(breakdown, BLOCKER_NAMES)
    overall = sorted(breakdown.items(), key=lambda i: i[1], reverse=True)
    recurring = [(t, c) for t, c in overall if c > 0]

    recurring_theme = recurring[0][0] if recurring else ""
    emerging_strength = growth[0][0] if growth else ""
    most_common_challenge = blockers[0][0] if blockers else ""

    return {
        "module": module,
        "scope": scope,
        "text_count": len(texts),
        "counts": _counts(user, module, scope),
        "recurring_theme": recurring_theme,
        "recurring_thought": evidence.get(recurring_theme, [""])[0]
        if recurring
        else "",
        "emerging_strength": emerging_strength,
        "most_common_challenge": most_common_challenge,
        "most_common_win": emerging_strength,
        "growth_themes": growth[:5],
        "blocker_themes": blockers[:5],
        "top_themes": recurring[:6],
        "suggested_focus": (
            f"{emerging_strength} appears most often."
            if emerging_strength
            else f"{most_common_challenge} appears most often."
            if most_common_challenge
            else "Capture more activity to see patterns."
        ),
    }


def analyze_modules(user, modules, scope="30d"):
    """Analyze exactly the selected modules combined.

    `modules` is an iterable of module keys (e.g. ['soullog', 'core_healing_path']).
    Only data from those modules is collected and analyzed. The returned dict
    mirrors `analyze` so templates need no special-casing.
    """
    THEMES, GROWTH_NAMES, BLOCKER_NAMES = _themes()
    module_list = [m for m in (modules or []) if m and m != "all"]

    texts = []
    counts = {}
    for m in module_list:
        texts += _collect_texts(user, m, scope)
        for label, value in _counts(user, m, scope).items():
            counts[label] = counts.get(label, 0) + value

    breakdown, evidence = _match(texts)
    growth = _rank(breakdown, GROWTH_NAMES)
    blockers = _rank(breakdown, BLOCKER_NAMES)
    overall = sorted(breakdown.items(), key=lambda i: i[1], reverse=True)
    recurring = [(t, c) for t, c in overall if c > 0]

    recurring_theme = recurring[0][0] if recurring else ""
    emerging_strength = growth[0][0] if growth else ""
    most_common_challenge = blockers[0][0] if blockers else ""

    return {
        "module": ",".join(module_list),
        "scope": scope,
        "text_count": len(texts),
        "counts": counts,
        "recurring_theme": recurring_theme,
        "recurring_thought": evidence.get(recurring_theme, [""])[0]
        if recurring
        else "",
        "emerging_strength": emerging_strength,
        "most_common_challenge": most_common_challenge,
        "most_common_win": emerging_strength,
        "growth_themes": growth[:5],
        "blocker_themes": blockers[:5],
        "top_themes": recurring[:6],
        "suggested_focus": (
            f"{emerging_strength} appears most often."
            if emerging_strength
            else f"{most_common_challenge} appears most often."
            if most_common_challenge
            else "Capture more activity to see patterns."
        ),
    }


def overall_summary(user, scope="30d", modules=None):
    """Aggregate the overall analysis + per-module snapshots.

    Only the module keys in `modules` are summarized. An empty list yields an
    empty summary (no hidden default to all modules).
    """
    keys = [m for m in (modules or []) if m and m != "all"]
    overall = analyze_modules(user, keys, scope)
    per_module = {m: analyze(user, m, scope) for m in keys}
    return {"overall": overall, "modules": per_module}


def think_it_through_analysis(user, scope="30d"):
    from soullog.models import SoulLog

    cutoff = _cutoff(scope)
    qs = SoulLog.objects.filter(user=user, entry_type="THINK_IT_THROUGH")
    if cutoff is not None:
        qs = (
            qs.filter(created_at__date__gte=cutoff)
            if not isinstance(cutoff, timezone.datetime)
            else qs.filter(created_at__gte=cutoff)
        )
    entries = list(qs.order_by("-created_at"))
    texts = [(e.content or "") for e in entries if (e.content or "").strip()]
    breakdown, evidence = _match(texts)

    questions = []
    for t in texts:
        for part in t.replace("\n", " ").split("?"):
            part = part.strip()
            if part and len(part) < 120:
                questions.append(part + "?")
    q_counts = {}
    for q in questions:
        q_counts[q] = q_counts.get(q, 0) + 1
    recurring_questions = sorted(q_counts.items(), key=lambda i: i[1], reverse=True)[:5]

    source_counts = {}
    for e in entries:
        src = (e.source_module or "").strip()
        if src:
            source_counts[src] = source_counts.get(src, 0) + 1
    most_common_sources = sorted(
        source_counts.items(), key=lambda i: i[1], reverse=True
    )[:5]

    overall = sorted(breakdown.items(), key=lambda i: i[1], reverse=True)
    explored_themes = [(t, c) for t, c in overall if c > 0][:6]

    return {
        "entry_count": len(entries),
        "recurring_questions": recurring_questions,
        "most_common_sources": most_common_sources,
        "most_explored_themes": explored_themes,
        "recurring_theme": explored_themes[0][0] if explored_themes else "",
        "suggested_focus": (
            f"{explored_themes[0][0]} comes up most."
            if explored_themes
            else "Capture more Think It Through entries to see patterns."
        ),
    }


def universal_analysis(user, scope="30d", modules=None):
    """Six universal dimensions across the selected modules — the Reports view.

    Reuses current_reality.services.universal_engine so Current Reality and
    Reports share one source of truth. No duplicated insights.
    `modules` optionally restricts the analysis to the given module keys.
    """
    from current_reality.services.universal_engine import build_reality

    reality = build_reality(user, scope, modules)
    return {
        "attention": reality["attention"],
        "meaning": reality["meaning"],
        "friction": reality["friction"],
        "direction": reality["direction"],
        "patterns": reality["patterns"],
        "change": reality["change"],
        "recent_insight": reality["recent_insight"],
        "suggested_focus": reality["suggested_focus"],
        "text_count": reality["text_count"],
    }


def compare_modules(user, module_a, scope, module_b=None, scope_b=None):
    """Compare two module+scope selections. Returns shared/unique/repeated/emerging themes.
    module_a/module_b are module keys; scope_a/scope_b are scope keys (default to scope)."""
    scope_a = scope
    scope_b = scope_b or scope

    def _themes_for(mod, sc):
        texts = _collect_texts(user, mod, sc)
        breakdown, _evidence = _match(texts)
        return breakdown

    a = _themes_for(module_a, scope_a)
    b = _themes_for(module_b, scope_b) if module_b else {}

    THEMES, _, _ = _themes()
    shared, unique_a, unique_b = [], [], []
    for t in THEMES:
        ca, cb = a.get(t, 0), b.get(t, 0)
        if ca > 0 and cb > 0:
            shared.append({"theme": t, "a": ca, "b": cb})
        elif ca > 0:
            unique_a.append({"theme": t, "count": ca})
        elif cb > 0:
            unique_b.append({"theme": t, "count": cb})

    shared.sort(key=lambda x: x["a"] + x["b"], reverse=True)
    unique_a.sort(key=lambda x: x["count"], reverse=True)
    unique_b.sort(key=lambda x: x["count"], reverse=True)

    repeated = []
    for t in THEMES:
        ca, cb = a.get(t, 0), b.get(t, 0)
        if ca >= 3 or cb >= 3:
            repeated.append({"theme": t, "a": ca, "b": cb})

    emerging = [
        {"theme": t, "count": b[t]}
        for t in THEMES
        if b.get(t, 0) > 0 and a.get(t, 0) == 0
    ]

    return {
        "module_a": module_a,
        "module_b": module_b,
        "scope_a": scope_a,
        "scope_b": scope_b,
        "shared": shared[:5],
        "unique_a": unique_a[:5],
        "unique_b": unique_b[:5],
        "repeated": repeated[:5],
        "emerging": emerging[:5],
    }