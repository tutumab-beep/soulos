from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponse
from django.core.paginator import Paginator
from django.db.models import Q
from django.utils import timezone
from datetime import date as _date, timedelta as _td
from .models import DailyDiary, SoulLog
from .diary_service import (
    diary_ppf,
    diary_to_export_text,
    ensure_missing_diaries,
    generate_daily_diary,
)


@login_required
def journal(request):
    ensure_missing_diaries(request.user)
    selected_date = request.GET.get("date")
    entries_queryset = SoulLog.objects.filter(user=request.user).order_by("-created_at")
    if selected_date:
        try:
            year, month, day = selected_date.split("-")
            entries_queryset = entries_queryset.filter(
                created_at__year=year,
                created_at__month=month,
                created_at__day=day,
            )
        except (ValueError, TypeError):
            pass

    saved_entry = None
    if request.GET.get("saved"):
        saved_entry = SoulLog.objects.filter(id=request.GET["saved"], user=request.user).first()
    paginator = Paginator(entries_queryset, 15)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    return render(
        request,
        "soullog/journal.html",
        {
            "entries": page_obj.object_list,
            "page_obj": page_obj,
            "is_paginated": page_obj.has_other_pages(),
            "selected_date": selected_date,
            "saved_entry": saved_entry,
        },
    )


@login_required
def add_entry(request):
    if request.method == "POST":
        content = request.POST.get("content", "")
        mood = request.POST.get("mood", "")
        tags = request.POST.get("tags", "")
        anchor = request.POST.get("anchor", "")
        entry_type = request.POST.get("entry_type", "JOURNAL")
        valid_types = {c[0] for c in SoulLog.ENTRY_TYPE_CHOICES}
        if entry_type not in valid_types:
            entry_type = "JOURNAL"
        linked_to_ego_balance = bool(request.POST.get("linked_to_ego_balance"))
        linked_to_four_forces = bool(request.POST.get("linked_to_four_forces"))
        entry = SoulLog.objects.create(
            user=request.user,
            content=content,
            mood=mood,
            tags=tags,
            anchor=anchor,
            entry_type=entry_type,
            linked_to_ego_balance=linked_to_ego_balance,
            linked_to_four_forces=linked_to_four_forces,
            past_influence=(request.POST.get("past_influence") or "").strip(),
            present_focus=(request.POST.get("present_focus") or "").strip(),
            future_direction=(request.POST.get("future_direction") or "").strip(),
        )
        return redirect(f"{reverse('soullog:journal')}?saved={entry.id}")
    return render(request, "soullog/add_entry.html")


@login_required
def think_it_through(request):
    """Universal 'Think It Through' scratch-pad. Saves into SoulLog with
    entry_type=THINK_IT_THROUGH. Returns JSON; never navigates."""
    if request.method != "POST":
        return JsonResponse({"ok": False, "error": "POST required"}, status=405)
    content = (request.POST.get("content") or "").strip()
    if not content:
        return JsonResponse({"ok": False, "error": "content required"}, status=400)
    entry = SoulLog.objects.create(
        user=request.user,
        content=content,
        entry_type="THINK_IT_THROUGH",
        source_module=(request.POST.get("source_module") or "").strip()[:64],
        source_record=(request.POST.get("source_record") or "").strip()[:64],
        original_question=(request.POST.get("original_question") or "").strip()[:200],
        created_from_think_it_through=True,
    )
    return JsonResponse({"ok": True, "id": entry.id})


@login_required
def edit_entry(request, entry_id):
    entry = get_object_or_404(SoulLog, id=entry_id, user=request.user)
    if request.method == "POST":
        entry.content = request.POST.get("content", entry.content)
        entry.mood = request.POST.get("mood", entry.mood)
        entry.tags = request.POST.get("tags", entry.tags)
        entry.anchor = request.POST.get("anchor", entry.anchor)
        entry_type = request.POST.get("entry_type", entry.entry_type)
        valid_types = {c[0] for c in SoulLog.ENTRY_TYPE_CHOICES}
        if entry_type in valid_types:
            entry.entry_type = entry_type
        entry.past_influence = request.POST.get("past_influence", entry.past_influence)
        entry.present_focus = request.POST.get("present_focus", entry.present_focus)
        entry.future_direction = request.POST.get("future_direction", entry.future_direction)
        entry.linked_to_ego_balance = bool(request.POST.get("linked_to_ego_balance"))
        entry.linked_to_four_forces = bool(request.POST.get("linked_to_four_forces"))
        entry.save()
        return redirect("soullog:journal")
    return render(request, "soullog/edit_entry.html", {"entry": entry})


@login_required
def delete_entry(request, entry_id):
    entry = get_object_or_404(SoulLog, id=entry_id, user=request.user)
    if request.method == "POST":
        entry.delete()
        return redirect("soullog:journal")
    return render(request, "soullog/delete_entry.html", {"entry": entry})


def _simple_pdf(lines):
    def esc(s):
        return (
            s.replace("\\", "\\\\")
            .replace("(", "\\(")
            .replace(")", "\\)")
            .encode("latin-1", "replace")
            .decode("latin-1")
        )

    content = (
        "BT /F1 11 Tf 50 800 Td 14 TL\n"
        + "\n".join(f"({esc(l[:110])}) Tj T*" for l in lines[:55])
        + "\nET"
    )
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        ("<< /Length %d >>\nstream\n%s\nendstream" % (len(content), content)).encode(
            "latin-1"
        ),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = b"%PDF-1.4\n"
    offsets = []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (i, o)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += b"trailer << /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (
        len(objs) + 1,
        xref,
    )
    return out


@login_required
def diary_list(request):
    ensure_missing_diaries(request.user)
    qs = DailyDiary.objects.filter(user=request.user)
    q = (request.GET.get("q") or "").strip()
    year, month, theme = (
        request.GET.get("year"),
        request.GET.get("month"),
        (request.GET.get("theme") or "").strip(),
    )
    selected_date = request.GET.get("date") or ""
    if selected_date:
        try:
            y, m, d = map(int, selected_date.split("-"))
            qs = qs.filter(date=_date(y, m, d))
        except ValueError:
            pass
    if year:
        qs = qs.filter(date__year=year)
    if month:
        qs = qs.filter(date__month=month)
    if theme:
        qs = qs.filter(themes__contains=[theme])
    if q:
        qs = qs.filter(
            Q(summary__icontains=q)
            | Q(narrative__icontains=q)
            | Q(key_insight__icontains=q)
            | Q(source_entries__icontains=q)
            | Q(date__icontains=q)
        )

    user_diaries_meta = list(
        DailyDiary.objects.filter(user=request.user).values_list("date", "themes")
    )
    all_themes = sorted(
        {
            t
            for _, themes in user_diaries_meta
            for t in (themes or [])
        }
    )
    years = sorted(
        {d.year for d, _ in user_diaries_meta if d},
        reverse=True,
    )

    paginator = Paginator(qs, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    diaries = list(page_obj.object_list)
    for diary in diaries:
        insight = (getattr(diary, "key_insight", None) or "").strip()
        if not insight:
            narrative = (getattr(diary, "narrative", None) or "").strip()
            for line in narrative.splitlines():
                line = line.strip()
                if (
                    line
                    and not line.startswith("On ")
                    and "entries were captured" not in line
                    and not line.endswith("2026")
                ):
                    insight = line
                    break
        diary.most_important_insight = insight[:160]

    months = [
        (1, "January"), (2, "February"), (3, "March"), (4, "April"),
        (5, "May"), (6, "June"), (7, "July"), (8, "August"),
        (9, "September"), (10, "October"), (11, "November"), (12, "December"),
    ]

    return render(
        request,
        "soullog/diary_list.html",
        {
            "diaries": diaries,
            "page_obj": page_obj,
            "is_paginated": page_obj.has_other_pages(),
            "q": q,
            "year": year or "",
            "month": month or "",
            "theme": theme,
            "selected_date": selected_date,
            "all_themes": all_themes,
            "years": years,
            "months": months,
        },
    )


@login_required
def diary_detail(request, diary_id):
    diary = get_object_or_404(DailyDiary, id=diary_id, user=request.user)
    prev = (
        DailyDiary.objects.filter(user=request.user, date__lt=diary.date)
        .order_by("-date")
        .first()
    )
    nxt = (
        DailyDiary.objects.filter(user=request.user, date__gt=diary.date)
        .order_by("date")
        .first()
    )
    return render(
        request,
        "soullog/diary_detail.html",
        {
            "diary": diary,
            "prev_diary": prev,
            "next_diary": nxt,
            "source_entries": diary.source_entries,
            "ppf": diary_ppf(diary),
        },
    )


@login_required
def diary_generate(request):
    """Generate/regenerate a diary for a date (default yesterday)."""
    if request.method != "POST":
        return redirect("soullog:diary_list")
    raw = request.POST.get("date") or ""
    try:
        y, m, d = map(int, raw.split("-"))
        target = _date(y, m, d)
    except (ValueError, AttributeError):
        target = timezone.localdate() - _td(days=1)
    diary = generate_daily_diary(request.user, target, regenerate=True)
    return (
        redirect("soullog:diary_detail", diary_id=diary.id)
        if diary
        else redirect("soullog:diary_list")
    )


@login_required
def diary_export(request, diary_id, fmt):
    diary = get_object_or_404(DailyDiary, id=diary_id, user=request.user)
    fmt = fmt.lower()
    if fmt == "pdf":
        resp = HttpResponse(
            _simple_pdf(diary_to_export_text(diary, "txt").splitlines()),
            content_type="application/pdf",
        )
    elif fmt == "md":
        resp = HttpResponse(
            diary_to_export_text(diary, "md"),
            content_type="text/markdown; charset=utf-8",
        )
    else:
        resp = HttpResponse(
            diary_to_export_text(diary, "txt"), content_type="text/plain; charset=utf-8"
        )
    ext = "pdf" if fmt == "pdf" else ("md" if fmt == "md" else "txt")
    resp["Content-Disposition"] = (
        f'attachment; filename="daily-diary-{diary.date.isoformat()}.{ext}"'
    )
    return resp


@login_required
def diary_sources(request, diary_id):
    """Lazy fragment: source entries are fetched only when expanded."""
    diary = get_object_or_404(DailyDiary, id=diary_id, user=request.user)
    return render(request, "soullog/_diary_sources.html", {"source_entries": diary.source_entries})