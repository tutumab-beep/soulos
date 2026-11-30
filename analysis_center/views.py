import csv
import json

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from .services import analyzer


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
    module = request.GET.get("module", "all")
    if module not in dict(analyzer.MODULES):
        module = "all"
    scope = request.GET.get("scope", "30d")
    if scope not in dict(analyzer.SCOPES):
        scope = "30d"

    result = analyzer.analyze(request.user, module, scope)
    overall = analyzer.overall_summary(request.user, scope) if module == "all" else None
    think_analysis = analyzer.think_it_through_analysis(request.user, scope)
    universal = analyzer.universal_analysis(request.user, scope)

    context = {
        "module": module,
        "scope": scope,
        "modules": analyzer.MODULES,
        "scopes": analyzer.SCOPES,
        "result": result,
        "overall": overall,
        "think_analysis": think_analysis,
        "universal": universal,
    }
    return render(request, "analysis_center/index.html", context)


@login_required
def report(request):
    module = request.GET.get("module", "all")
    if module not in dict(analyzer.MODULES):
        module = "all"
    scope = request.GET.get("scope", "30d")
    if scope not in dict(analyzer.SCOPES):
        scope = "30d"
    fmt = request.GET.get("format", "pdf")

    result = analyzer.analyze(request.user, module, scope)
    think = analyzer.think_it_through_analysis(request.user, scope)
    ts = timezone.now().strftime("%Y%m%d_%H%M%S")
    base = f"soulos_report_{request.user.username}_{module}_{scope}_{ts}"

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
        w.writerow(["Module", dict(analyzer.MODULES).get(module, module)])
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

    # default: PDF
    resp = HttpResponse(
        _pdf(_report_lines(request.user, module, scope, result, think)),
        content_type="application/pdf",
    )
    resp["Content-Disposition"] = f"attachment; filename={base}.pdf"
    return resp
