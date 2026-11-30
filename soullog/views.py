from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.core.paginator import Paginator
from .models import SoulLog


@login_required
def journal(request):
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
        SoulLog.objects.create(
            user=request.user,
            content=content,
            mood=mood,
            tags=tags,
            anchor=anchor,
            entry_type=entry_type,
            linked_to_ego_balance=linked_to_ego_balance,
            linked_to_four_forces=linked_to_four_forces,
        )
        return redirect("soullog:journal")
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
