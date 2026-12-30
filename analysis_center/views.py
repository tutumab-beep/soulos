import csv
import json

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from daily_alignment.models import Ritual, RitualCompletion
from .services import analyzer


def _selected_modules(request):
    valid_keys = {k for k, _ in analyzer.MODULES if k != "all"}
    selected = []
    for raw in request.GET.getlist("modules"):
        for part in raw.split(","):
            key = part.strip()
            if key in valid_keys and key not in selected:
                selected.append(key)
    order = [k for k, _ in analyzer.MODULES if k != "all"]
    return [k for k in order if k in selected]


def _scope_days(scope):
    mapping = {
        "today": 1,
        "7d": 7,
        "14d": 14,
        "30d": 30,
        "60d": 60,
        "90d": 90,
    }
    return mapping.get(scope)


def _window_streak(ritual_ids, today, max_days=30):
    if not ritual_ids:
        return 0
    total = len(ritual_ids)
    streak = 0
    for offset in range(max_days):
        day = today - timezone.timedelta(days=offset)
        done = (
            RitualCompletion.objects.filter(
                ritual_id__in=ritual_ids, date=day, completed=True
            )
            .values("ritual_id")
            .distinct()
            .count()
        )
        if done == total:
            streak += 1
        else:
            break
    return streak


def _build_ritual_stats(user, scope):
    today = timezone.now().date()
    days = _scope_days(scope)
    start_date = (today - timezone.timedelta(days=days - 1)) if days else None

    rituals = list(Ritual.objects.filter(user=user))
    by_cat = {"MORNING": [], "DAY": [], "EVENING": []}
    for r in rituals:
        if r.category in by_cat:
            by_cat[r.category].append(r.id)

    completions_qs = RitualCompletion.objects.filter(
        ritual__user=user, completed=True
    )
    if start_date:
        completions_qs = completions_qs.filter(date__gte=start_date, date__lte=today)

    completion_rows = list(completions_qs.values("ritual_id", "date", "ritual__category"))
    total_completed = len(completion_rows)

    if start_date:
        period_days = (today - start_date).days + 1
    else:
        dates = {row["date"] for row in completion_rows}
        period_days = len(dates) if dates else 1

    ritual_count = len(rituals)
    expected_checkins = ritual_count * period_days
    overall_rate = (
        round((total_completed / expected_checkins) * 100)
        if expected_checkins > 0
        else 0
    )

    active_categories = [cat for cat, ids in by_cat.items() if ids]
    completed_by_date_cat = {}
    for row in completion_rows:
        completed_by_date_cat.setdefault(row["date"], set()).add(row["ritual__category"])

    full_days = 0
    if active_categories:
        active_set = set(active_categories)
        for _d, cats in completed_by_date_cat.items():
            if active_set.issubset(cats):
                full_days += 1
    full_day_rate = (
        round((full_days / period_days) * 100) if active_categories else 0
    )

    windows = []
    labels = [
        ("MORNING", "Morning"),
        ("DAY", "Day"),
        ("EVENING", "Evening"),
    ]
    for cat, label in labels:
        ids = by_cat[cat]
        count = len(ids)
        done_count = sum(1 for row in completion_rows if row["ritual__category"] == cat)
        expected = count * period_days
        rate = round((done_count / expected) * 100) if expected > 0 else 0
        windows.append(
            {
                "key": cat,
                "label": label,
                "ritual_count": count,
                "completed_count": done_count,
                "rate": rate,
                "streak": _window_streak(ids, today),
            }
        )

    return {
        "has_rituals": ritual_count > 0,
        "ritual_count": ritual_count,
        "total_completed": total_completed,
        "overall_rate": overall_rate,
        "full_days": full_days,
        "period_days": period_days,
        "full_day_rate": full_day_rate,
        "active_window_count": len(active_categories),
        "windows": windows,
    }


def _has_source_data(selected_modules, result, overall, visibility):
    if not selected_modules:
        return False
    if (visibility or {}).get("total_items", 0) > 0:
        return True
    if (result or {}).get("text_count", 0) > 0:
        return True
    overall_dict = (overall or {}).get("overall") or {}
    if overall_dict.get("has_data") or overall_dict.get("text_count", 0) > 0:
        return True
    counts = (result or {}).get("counts") or {}
    return any((v or 0) > 0 for v in counts.values())


def _empty_result(module_slug, scope):
    return {
        "module": module_slug,
        "scope": scope,
        "has_data": False,
        "text_count": 0,
        "counts": {},
        "recurring_theme": "",
        "recurring_thought": "",
        "emerging_strength": "",
        "most_common_challenge": "",
        "most_common_win": "",
        "growth_themes": [],
        "blocker_themes": [],
        "top_themes": [],
        "suggested_focus": "",
    }


def _empty_universal():
    return {
        "attention": "",
        "meaning": "",
        "friction": "",
        "direction": "",
        "patterns": "",
        "change": "",
        "recent_insight": "",
        "suggested_focus": "",
        "text_count": 0,
    }


def _pdf(lines):
    def esc(s):
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    content = ["BT", "/F1 12 Tf", "50 740 Td"]
    for i, line in enumerate(lines):
        content.append(f"({esc(line)}) Tj" if i == 0 else f"0 -16 Td ({esc(line)}) Tj")
    content.append("ET")
    stream = "\n".join(content).encode("latin-1", "replace")
    objs = [
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Resources<</Font<</F1 5 0 R>>>>/Contents 4 0 R>>",
        b"<</Length "
        + str(len(stream)).encode()
        + b">>stream\n"
        + stream
        + b"\nendstream",
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objs, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj".encode() + obj + b"endobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n".encode() + b"0000000000 65535 f \n"
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer<</Size {len(objs) + 1}/Root 1 0 R>>\nstartxref\n{xref}\n%%EOF".encode()
    return bytes(out)


def _report_lines(user, module, scope, result, think=None):
    lines = [
        "SoulOS Analysis Report",
        f"User: {user.username}",
        f"Module: {dict(analyzer.MODULES).get(module, module)}",
        f"Scope: {dict(analyzer.SCOPES).get(scope, scope)}",
        f"Generated: {timezone.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        f"Activity items analyzed: {result['text_count']}",
        f"Recurring theme: {result['recurring_theme'] or '-'}",
        f"Emerging strength: {result['emerging_strength'] or '-'}",
        f"Most common challenge: {result['most_common_challenge'] or '-'}",
        f"Suggested focus: {result['suggested_focus']}",
        "",
        "Top themes:",
    ]
    for theme, count in result["top_themes"]:
        lines.append(f"  - {theme}: {count}")
    if think is not None:
        lines += [
            "",
            "Think It Through Summary:",
            f"  Entries: {think['entry_count']}",
            f"  Recurring theme: {think['recurring_theme'] or '-'}",
        ]
        for q, c in think["recurring_questions"][:5]:
            lines.append(f"  Q: {q} ({c})")
        for src, c in think["most_common_sources"][:5]:
            lines.append(f"  Source: {src} ({c})")
        for t, c in think["most_explored_themes"][:5]:
            lines.append(f"  Theme: {t} ({c})")
    return lines


@login_required
def index(request):
    scope = request.GET.get("scope", "30d")
    if scope not in dict(analyzer.SCOPES):
        scope = "30d"

    selected_modules = _selected_modules(request)

    from .services.visibility_engine import build_visibility
    visibility = build_visibility(request.user, scope, selected_modules) if selected_modules else {"total_items": 0}

    result = analyzer.analyze_modules(request.user, selected_modules, scope) if selected_modules else _empty_result("", scope)
    overall = analyzer.overall_summary(request.user, scope, selected_modules) if selected_modules else {"overall": _empty_result("", scope), "modules": {}}

    has_analysis_data = _has_source_data(selected_modules, result, overall, visibility)

    if has_analysis_data:
        think_analysis = (
            analyzer.think_it_through_analysis(request.user, scope)
            if "soullog" in selected_modules
            else None
        )
        universal = analyzer.universal_analysis(request.user, scope, selected_modules)

        from .services.meaning_engine import build_meaning
        meaning = build_meaning(request.user, scope, selected_modules)

        from .services.interrupting_thoughts_engine import build_interrupting_thoughts
        interrupting = build_interrupting_thoughts(request.user, scope, selected_modules)
    else:
        result = _empty_result(",".join(selected_modules), scope)
        overall = {"overall": _empty_result(",".join(selected_modules), scope), "modules": {}}
        think_analysis = None
        universal = _empty_universal()
        meaning = {}
        interrupting = {}

    from .services.unactioned_thoughts_engine import build_unactioned_analytics
    unactioned = build_unactioned_analytics(request.user)

    ritual_stats = _build_ritual_stats(request.user, scope)

    module_labels = {k: v for k, v in analyzer.MODULES}
    scope_labels = {k: v for k, v in analyzer.SCOPES}
    scope_display = {
        "date_range": scope_labels.get(scope, scope),
        "modules": [module_labels.get(m, m) for m in selected_modules],
        "entries": visibility.get("total_items", 0) if has_analysis_data else 0,
    }

    context = {
        "scope": scope,
        "modules": analyzer.MODULES,
        "scopes": analyzer.SCOPES,
        "selected_modules": selected_modules,
        "has_analysis_data": has_analysis_data,
        "result": result,
        "overall": overall,
        "think_analysis": think_analysis,
        "universal": universal,
        "visibility": visibility,
        "meaning": meaning,
        "scope_display": scope_display,
        "interrupting": interrupting,
        "unactioned": unactioned,
        "ritual_stats": ritual_stats,
    }
    if has_analysis_data:
        try:
            from system_apps.dashboard_app.life import build_timeline
            tl = build_timeline(request.user)
            context["life_direction"] = {
                "past_themes": tl["past"]["themes"],
                "current_themes": [d["theme"] for d in tl.get("_x", [])] or result.get("top_themes", []),
                "future_themes": [d.get("direction", "") for d in tl["future"]["directions"] if d.get("direction")],
                "alignment_trend": tl["future"]["alignment_trend"],
                "emerging_patterns": tl["past"]["healing_insights"],
                "growth_trend": tl["alignment"],
            }
        except Exception:
            context["life_direction"] = {}
    else:
        context["life_direction"] = {}
    return render(request, "analysis_center/index.html", context)


@login_required
def report(request):
    scope = request.GET.get("scope", "30d")
    if scope not in dict(analyzer.SCOPES):
        scope = "30d"
    fmt = request.GET.get("format", "pdf")

    selected_modules = _selected_modules(request)

    result = (
        analyzer.analyze_modules(request.user, selected_modules, scope)
        if selected_modules
        else _empty_result("", scope)
    )
    has_data = bool(selected_modules) and (
        bool(result.get("has_data"))
        or (result.get("text_count") or 0) > 0
        or any((v or 0) > 0 for v in (result.get("counts") or {}).values())
    )
    if not has_data:
        return HttpResponse(
            "No analysis data available for the selected modules and scope.",
            status=204,
        )

    think = (
        analyzer.think_it_through_analysis(request.user, scope)
        if "soullog" in selected_modules
        else None
    )
    ts = timezone.now().strftime("%Y%m%d_%H%M%S")
    mod_slug = "-".join(selected_modules) if selected_modules else "none"
    base = f"soulos_report_{request.user.username}_{mod_slug}_{scope}_{ts}"

    if fmt == "json":
        resp = HttpResponse(
            json.dumps({"analysis": result, "think_it_through": think}, indent=2),
            content_type="application/json",
        )
        resp["Content-Disposition"] = f"attachment; filename={base}.json"
        return resp
    if fmt == "csv":
        resp = HttpResponse(content_type="text/csv")
        resp["Content-Disposition"] = f"attachment; filename={base}.csv"
        w = csv.writer(resp)
        w.writerow(["SoulOS Analysis Report"])
        w.writerow(["User", request.user.username])
        w.writerow(["Modules", ", ".join(selected_modules)])
        w.writerow(["Scope", dict(analyzer.SCOPES).get(scope, scope)])
        w.writerow([])
        w.writerow(["Metric", "Value"])
        w.writerow(["Activity items", result["text_count"]])
        w.writerow(["Recurring theme", result["recurring_theme"]])
        w.writerow(["Emerging strength", result["emerging_strength"]])
        w.writerow(["Most common challenge", result["most_common_challenge"]])
        w.writerow(["Suggested focus", result["suggested_focus"]])
        w.writerow([])
        w.writerow(["Theme", "Count"])
        for theme, count in result["top_themes"]:
            w.writerow([theme, count])
        if think is not None:
            w.writerow([])
            w.writerow(["Think It Through Summary"])
            w.writerow(["Entries", think["entry_count"]])
            w.writerow(["Recurring theme", think["recurring_theme"]])
            w.writerow([])
            w.writerow(["Recurring Question", "Count"])
            for q, c in think["recurring_questions"]:
                w.writerow([q, c])
            w.writerow([])
            w.writerow(["Most Common Source", "Count"])
            for src, c in think["most_common_sources"]:
                w.writerow([src, c])
        return resp

    module_label = ", ".join(selected_modules) if selected_modules else "none"
    resp = HttpResponse(
        _pdf(_report_lines(request.user, module_label, scope, result, think)),
        content_type="application/pdf",
    )
    resp["Content-Disposition"] = f"attachment; filename={base}.pdf"
    return resp