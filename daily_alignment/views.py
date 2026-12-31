import random

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.urls import reverse
from django.utils import timezone
from datetime import date as dt_date, timedelta
from .models import (
    DesiredFuture,
    DailyPlan,
    DayPlanItem,
    Priority,
    DailyTask,
    Ritual,
    RitualCompletion,
    DailyReflection,
)
from .forms import (
    DailyPlanForm,
    PriorityForm,
    DailyTaskForm,
    RitualForm,
    DailyReflectionForm,
)


def thought_capture_queryset(user, include_archived=False):
    """Single source of truth for the active Thought Capture entries.

    Matches exactly what the Thought Capture UI displays: the current day's
    DailyPlan tasks for the user. Archived tasks are excluded unless requested.
    """
    today = timezone.localdate()
    qs = DailyTask.objects.filter(daily_plan__user=user, daily_plan__date=today)
    if not include_archived:
        qs = qs.filter(archived=False)
    return qs


def _ritual_streak(rituals_qs, today, days=30):
    total = rituals_qs.count()
    if total == 0:
        return 0
    streak = 0
    for i in range(days):
        check_date = today - timezone.timedelta(days=i)
        done = RitualCompletion.objects.filter(
            ritual__in=rituals_qs, date=check_date, completed=True
        ).count()
        if done == total:
            streak += 1
        else:
            break
    return streak


@login_required
def dashboard(request):
    today = timezone.localdate()
    plan, created = DailyPlan.objects.get_or_create(
        user=request.user, date=today, defaults={"energy_level": "MEDIUM"}
    )
    priorities = plan.priorities.all()
    tasks = thought_capture_queryset(request.user)
    search_q = (request.GET.get("q") or "").strip()
    type_filter = (request.GET.get("type") or "").strip()
    if search_q:
        tasks = tasks.filter(title__icontains=search_q)
    if type_filter:
        tasks = tasks.filter(thought_type=type_filter)
    archived_count = (
        thought_capture_queryset(request.user, include_archived=True)
        .filter(archived=True)
        .count()
    )
    completed_tasks = tasks.filter(completed=True).count()
    total_tasks = tasks.count()
    completed_priorities = priorities.filter(completed=True).count()
    total_priorities = priorities.count()
    progress_percent = (
        int((completed_priorities / 3) * 100) if total_priorities > 0 else 0
    )

    morning_rituals = Ritual.objects.filter(user=request.user, category="MORNING")
    day_rituals = Ritual.objects.filter(user=request.user, category="DAY")
    evening_rituals = Ritual.objects.filter(user=request.user, category="EVENING")

    morning_completions = RitualCompletion.objects.filter(
        ritual__in=morning_rituals, date=today, completed=True
    ).count()
    day_completions = RitualCompletion.objects.filter(
        ritual__in=day_rituals, date=today, completed=True
    ).count()
    evening_completions = RitualCompletion.objects.filter(
        ritual__in=evening_rituals, date=today, completed=True
    ).count()

    morning_streak = _ritual_streak(morning_rituals, today)
    day_streak = _ritual_streak(day_rituals, today)
    evening_streak = _ritual_streak(evening_rituals, today)

    energy_messages = {
        "LOW": "Focus on completing one meaningful task today.",
        "MEDIUM": "Maintain steady momentum.",
        "HIGH": "You have energy to push your priorities further.",
    }
    try:
        from current_reality.services.reality_engine import analyze_for_user

        reality_summary = analyze_for_user(request.user)
    except Exception:
        reality_summary = {
            "dominant_theme": "",
            "secondary_theme": "",
            "thought_count": 0,
            "theme_breakdown": {},
        }
    if request.method == "POST":
        form = DailyPlanForm(request.POST, instance=plan)
        if form.is_valid():
            form.save()
            return redirect("daily_alignment:dashboard")
    else:
        form = DailyPlanForm(instance=plan)

    context = {
        "plan": plan,
        "priorities": priorities,
        "tasks": tasks,
        "completed_tasks": completed_tasks,
        "total_tasks": total_tasks,
        "completed_priorities": completed_priorities,
        "total_priorities": total_priorities,
        "progress_percent": progress_percent,
        "morning_rituals": morning_rituals,
        "day_rituals": day_rituals,
        "evening_rituals": evening_rituals,
        "morning_completions": morning_completions,
        "day_completions": day_completions,
        "evening_completions": evening_completions,
        "morning_streak": morning_streak,
        "day_streak": day_streak,
        "evening_streak": evening_streak,
        "energy_messages": energy_messages,
        "reality_summary": reality_summary,
        "form": form,
        "archived_count": archived_count,
        "search_q": search_q,
        "type_filter": type_filter,
    }

    try:
        from soul_anticipate.models import AlignmentEntry

        latest_alignment = (
            AlignmentEntry.objects.filter(future_direction__user=request.user)
            .order_by("-entry_date")
            .first()
        )
        context["latest_alignment"] = latest_alignment
    except Exception:
        context["latest_alignment"] = None

    try:
        from system_apps.dashboard_app.life import alignment_gap, get_desired_future

        context["desired_future"] = (
            DesiredFuture.objects.filter(user=request.user, is_active=True)
            .order_by("-updated_at")
            .first()
            or DesiredFuture.objects.filter(user=request.user)
            .order_by("-updated_at")
            .first()
        )
        context["alignment_info"] = alignment_gap(request.user)
        context["life_future"] = get_desired_future(request.user)
    except Exception:
        context["desired_future"] = None
        context["alignment_info"] = {"score": None, "lines": []}
    return render(request, "daily_alignment/dashboard.html", context)


@login_required
def add_priority(request):
    today = timezone.localdate()
    plan, created = DailyPlan.objects.get_or_create(user=request.user, date=today)
    if plan.priorities.count() >= 3:
        return redirect("daily_alignment:dashboard")
    if request.method == "POST":
        form = PriorityForm(request.POST)
        if form.is_valid():
            priority = form.save(commit=False)
            priority.daily_plan = plan
            priority.save()
    return redirect("daily_alignment:dashboard")


@login_required
def toggle_priority(request, priority_id):
    priority = get_object_or_404(
        Priority, id=priority_id, daily_plan__user=request.user
    )
    priority.completed = not priority.completed
    priority.save()
    return redirect("daily_alignment:dashboard")


@login_required
def delete_priority(request, priority_id):
    priority = get_object_or_404(
        Priority, id=priority_id, daily_plan__user=request.user
    )
    priority.delete()
    return redirect("daily_alignment:dashboard")


@login_required
def edit_priority(request, priority_id):
    priority = get_object_or_404(
        Priority, id=priority_id, daily_plan__user=request.user
    )
    if request.method == "POST":
        form = PriorityForm(request.POST, instance=priority)
        if form.is_valid():
            form.save()
    return redirect("daily_alignment:dashboard")


@login_required
def add_task(request):
    today = timezone.localdate()
    plan, created = DailyPlan.objects.get_or_create(user=request.user, date=today)
    if request.method == "POST":
        form = DailyTaskForm(request.POST)
        if form.is_valid():
            task = form.save(commit=False)
            task.daily_plan = plan
            task.save()
    return redirect("daily_alignment:dashboard")


@login_required
def archive_task(request, task_id):
    task = get_object_or_404(DailyTask, id=task_id, daily_plan__user=request.user)
    task.archived = not task.archived
    task.save()
    return redirect("daily_alignment:dashboard")


@login_required
def toggle_task(request, task_id):
    task = get_object_or_404(DailyTask, id=task_id, daily_plan__user=request.user)
    task.completed = not task.completed
    task.save()
    return redirect("daily_alignment:dashboard")


@login_required
def delete_task(request, task_id):
    task = get_object_or_404(DailyTask, id=task_id, daily_plan__user=request.user)
    task.delete()
    return redirect("daily_alignment:dashboard")


@login_required
def edit_task(request, task_id):
    task = get_object_or_404(DailyTask, id=task_id, daily_plan__user=request.user)
    if request.method == "POST":
        form = DailyTaskForm(request.POST, instance=task)
        if form.is_valid():
            form.save()
            return redirect("daily_alignment:dashboard")
    else:
        form = DailyTaskForm(instance=task)
    return render(
        request, "daily_alignment/edit_task.html", {"form": form, "task": task}
    )


@login_required
def save_mantra(request):
    today = timezone.localdate()
    plan, created = DailyPlan.objects.get_or_create(user=request.user, date=today)
    if request.method == "POST":
        plan.mantra = request.POST.get("mantra", plan.mantra)
        plan.save()
    return redirect("daily_alignment:dashboard")


@login_required
def random_inspiration(request):
    inspirations = [
        "Face tension instead of avoiding it.",
        "Focus on progress, not perfection.",
        "Speak clearly even when uncomfortable.",
        "Pay attention before reacting.",
        "Complete what matters most.",
        "Stay present in difficult conversations.",
        "Choose consistency over intensity.",
        "Focus on what you can control.",
        "Notice before reacting.",
        "Move forward one step at a time.",
    ]
    today = timezone.localdate()
    plan, created = DailyPlan.objects.get_or_create(user=request.user, date=today)
    plan.mantra = random.choice(inspirations)
    plan.save()
    return redirect("daily_alignment:dashboard")


@login_required
def rituals(request):
    morning_rituals = Ritual.objects.filter(user=request.user, category="MORNING")
    day_rituals = Ritual.objects.filter(user=request.user, category="DAY")
    evening_rituals = Ritual.objects.filter(user=request.user, category="EVENING")
    today = timezone.localdate()

    morning_streak = _ritual_streak(morning_rituals, today)
    day_streak = _ritual_streak(day_rituals, today)
    evening_streak = _ritual_streak(evening_rituals, today)

    if request.method == "POST":
        if "create_ritual" in request.POST:
            form = RitualForm(request.POST)
            if form.is_valid():
                ritual = form.save(commit=False)
                ritual.user = request.user
                ritual.save()
        elif "toggle_ritual" in request.POST:
            ritual_id = request.POST.get("ritual_id")
            ritual = get_object_or_404(Ritual, id=ritual_id, user=request.user)
            completion, created = RitualCompletion.objects.get_or_create(
                ritual=ritual, date=today, defaults={"completed": True}
            )
            if not created:
                completion.completed = not completion.completed
                completion.save()
        elif "delete_ritual" in request.POST:
            ritual_id = request.POST.get("ritual_id")
            ritual = get_object_or_404(Ritual, id=ritual_id, user=request.user)
            ritual.delete()
        return redirect("daily_alignment:rituals")

    ritual_form = RitualForm()
    context = {
        "morning_rituals": morning_rituals,
        "day_rituals": day_rituals,
        "evening_rituals": evening_rituals,
        "ritual_form": ritual_form,
        "morning_streak": morning_streak,
        "day_streak": day_streak,
        "evening_streak": evening_streak,
        "today": today,
    }
    return render(request, "daily_alignment/rituals.html", context)


@login_required
def reflection(request):
    today = timezone.localdate()
    reflection_obj, created = DailyReflection.objects.get_or_create(
        user=request.user, date=today
    )
    previous_reflections = (
        DailyReflection.objects.filter(user=request.user)
        .exclude(date=today)
        .order_by("-date")[:5]
    )
    if request.method == "POST":
        form = DailyReflectionForm(request.POST, instance=reflection_obj)
        if form.is_valid():
            form.save()
            return redirect("daily_alignment:reflection")
    else:
        form = DailyReflectionForm(instance=reflection_obj)
    context = {
        "form": form,
        "reflection": reflection_obj,
        "previous_reflections": previous_reflections,
    }
    return render(request, "daily_alignment/reflection.html", context)


UNACTIONED_DAYS = 5


def unactioned_queryset(user):
    cutoff = timezone.now() - timezone.timedelta(days=UNACTIONED_DAYS)
    return (
        DailyTask.objects.filter(
            daily_plan__user=user,
            completed=False,
            archived=False,
            created_at__lt=cutoff,
        )
        .order_by("created_at")
        .select_related("daily_plan")
    )


def _origin_label(task):
    if task.source_module:
        return task.source_module
    if task.source:
        return "Thought Capture"
    return "Thought Capture"


@login_required
def unactioned(request):
    tasks = list(unactioned_queryset(request.user))
    for t in tasks:
        t.origin = _origin_label(t)
    context = {
        "tasks": tasks,
        "total": len(tasks),
        "days": UNACTIONED_DAYS,
    }
    return render(request, "daily_alignment/unactioned.html", context)


@login_required
def restore_thought(request, task_id):
    task = get_object_or_404(DailyTask, id=task_id, daily_plan__user=request.user)
    target = (request.POST.get("target") or "daily_alignment").strip()[:64]
    target_labels = {
        "original": "Original Module",
        "thought_capture": "Thought Capture",
        "current_reality": "Current Reality",
        "daily_alignment": "Daily Alignment",
        "core_healing_path": "Core Healing Path",
        "awareness_recall": "Awareness Recall",
    }
    today = timezone.localdate()
    plan, _ = DailyPlan.objects.get_or_create(
        user=request.user, date=today, defaults={"energy_level": "MEDIUM"}
    )
    if not task.source_record:
        task.source_record = task.created_at.strftime("%Y-%m-%d")
    task.daily_plan = plan
    task.archived = False
    task.completed = False
    task.source = "restored"
    task.source_module = target_labels.get(target, target)[:64]
    task.save()
    DailyTask.objects.filter(pk=task.pk).update(created_at=timezone.now())
    return redirect("daily_alignment:dashboard")


@login_required
def quick_capture(request):
    if request.method == "POST":
        title = (request.POST.get("title") or "").strip()
        if title:
            today = timezone.localdate()
            plan, _ = DailyPlan.objects.get_or_create(
                user=request.user, date=today, defaults={"energy_level": "MEDIUM"}
            )
            DailyTask.objects.create(
                daily_plan=plan,
                title=title,
                thought_type="THOUGHT",
            )
    return redirect(request.META.get("HTTP_REFERER") or "daily_alignment:dashboard")


@login_required
def save_desired_future(request):
    if request.method != "POST":
        return redirect("daily_alignment:dashboard")
    DesiredFuture.objects.filter(user=request.user, is_active=True).update(
        is_active=False
    )
    DesiredFuture.objects.create(
        user=request.user,
        is_active=True,
        direction=(request.POST.get("direction") or "").strip(),
        why_it_matters=(request.POST.get("why_it_matters") or "").strip(),
        future_statement=(request.POST.get("future_statement") or "").strip(),
    )
    return redirect("daily_alignment:dashboard")


def _resolve_plan_date(request):
    """Resolve target_date (defaulting to local today) and horizon label."""
    today = timezone.localdate()
    tomorrow = today + timedelta(days=1)

    raw_date = (
        request.POST.get("target_date")
        if request.method == "POST"
        else request.GET.get("date")
    ) or ""
    raw_horizon = (
        request.POST.get("horizon")
        if request.method == "POST"
        else request.GET.get("horizon")
    ) or ""

    parsed_date = None
    if raw_date:
        try:
            parsed_date = dt_date.fromisoformat(raw_date.strip())
        except ValueError:
            parsed_date = None

    if parsed_date is None:
        if raw_horizon == "tomorrow":
            parsed_date = tomorrow
        else:
            parsed_date = today

    if raw_horizon in {"now", "today", "tomorrow", "custom"}:
        horizon = raw_horizon
    elif parsed_date == today:
        horizon = "today"
    elif parsed_date == tomorrow:
        horizon = "tomorrow"
    else:
        horizon = "custom"

    return parsed_date, horizon, today, tomorrow


def _day_plan_redirect(target_date, horizon=""):
    url = f"{reverse('daily_alignment:day_plan')}?date={target_date.isoformat()}"
    if horizon:
        url += f"&horizon={horizon}"
    return redirect(url)


def _clean_section(raw):
    value = " ".join((raw or "").split()).strip()[:64]
    return value or "General"


@login_required
def day_plan(request):
    """Day Plan - universal Big-3-style task list with custom sections (no mantra)."""
    target_date, horizon, today, tomorrow = _resolve_plan_date(request)
    plan, _ = DailyPlan.objects.get_or_create(
        user=request.user,
        date=target_date,
        defaults={"energy_level": "MEDIUM"},
    )

    if request.method == "POST":
        intention = (request.POST.get("intention") or "").strip()
        energy_level = request.POST.get("energy_level", "MEDIUM")
        if energy_level not in {"LOW", "MEDIUM", "HIGH"}:
            energy_level = "MEDIUM"

        if len(intention) > 200:
            messages.error(request, "Intention must be 200 characters or less.")
        else:
            plan.intention = intention
            plan.energy_level = energy_level
            plan.save()
            messages.success(request, f"Framing saved for {target_date}.")
            return _day_plan_redirect(target_date, horizon)

    section_filter = " ".join((request.GET.get("section") or "").split()).strip()
    all_items = list(plan.items.all())

    recent_sections = list(
        DayPlanItem.objects.filter(daily_plan__user=request.user)
        .exclude(section="")
        .values_list("section", flat=True)
        .distinct()
    )
    suggested_sections = []
    for name in ["General", "Focus", "Errands", "Study", "Home"] + recent_sections:
        cleaned = _clean_section(name)
        if cleaned not in suggested_sections:
            suggested_sections.append(cleaned)

    filtered_items = (
        [
            i
            for i in all_items
            if _clean_section(i.section).lower() == section_filter.lower()
        ]
        if section_filter
        else all_items
    )

    grouped_map = {}
    for item in filtered_items:
        sec = _clean_section(item.section)
        grouped_map.setdefault(sec, []).append(item)

    sections_grouped = [
        {"name": name, "items": sec_items} for name, sec_items in grouped_map.items()
    ]

    prev_plan = (
        DailyPlan.objects.filter(user=request.user, date__lt=target_date)
        .prefetch_related("items")
        .order_by("-date")
        .first()
    )
    rollover_items = (
        list(prev_plan.items.filter(completed=False)) if prev_plan else []
    )

    today_plan = DailyPlan.objects.filter(user=request.user, date=today).first()
    big_3 = list(today_plan.priorities.all()) if today_plan else []

    recent_plans = list(
        DailyPlan.objects.filter(user=request.user)
        .prefetch_related("items")
        .order_by("-date", "-id")[:10]
    )
    for p in recent_plans:
        p_items = list(p.items.all())
        p.item_count = len(p_items)
        p.done_count = sum(1 for item in p_items if item.completed)

    done_count = sum(1 for item in all_items if item.completed)

    context = {
        "plan": plan,
        "items": filtered_items,
        "sections_grouped": sections_grouped,
        "section_filter": section_filter,
        "suggested_sections": suggested_sections,
        "total_items": len(all_items),
        "done_count": done_count,
        "rollover_items": rollover_items,
        "rollover_from_date": prev_plan.date if (prev_plan and rollover_items) else None,
        "big_3": big_3,
        "target_date": target_date,
        "horizon": horizon,
        "today": today,
        "tomorrow": tomorrow,
        "recent_plans": recent_plans,
    }
    return render(request, "daily_alignment/day_plan.html", context)


plan_tomorrow = day_plan


@login_required
def add_day_plan_item(request):
    if request.method != "POST":
        return redirect("daily_alignment:day_plan")
    target_date, horizon, _, _ = _resolve_plan_date(request)
    plan, _ = DailyPlan.objects.get_or_create(
        user=request.user, date=target_date, defaults={"energy_level": "MEDIUM"}
    )
    title = (request.POST.get("title") or "").strip()
    section = _clean_section(request.POST.get("section"))
    time_hint = (request.POST.get("time_hint") or "").strip()[:32]
    if title:
        DayPlanItem.objects.create(
            daily_plan=plan,
            section=section,
            title=title[:200],
            time_hint=time_hint,
            sort_order=plan.items.count(),
        )
    return _day_plan_redirect(target_date, horizon)


@login_required
def toggle_day_plan_item(request, item_id):
    item = get_object_or_404(DayPlanItem, id=item_id, daily_plan__user=request.user)
    item.completed = not item.completed
    item.save()
    return _day_plan_redirect(item.daily_plan.date)


@login_required
def delete_day_plan_item(request, item_id):
    item = get_object_or_404(DayPlanItem, id=item_id, daily_plan__user=request.user)
    plan_date = item.daily_plan.date
    if request.method == "POST":
        item.delete()
    return _day_plan_redirect(plan_date)


@login_required
def import_big_3_to_day_plan(request):
    if request.method != "POST":
        return redirect("daily_alignment:day_plan")
    target_date, horizon, today, _ = _resolve_plan_date(request)
    plan, _ = DailyPlan.objects.get_or_create(
        user=request.user, date=target_date, defaults={"energy_level": "MEDIUM"}
    )
    section = _clean_section(request.POST.get("section") or "Focus")
    today_plan = DailyPlan.objects.filter(user=request.user, date=today).first()
    existing_titles = {
        t.strip().lower() for t in plan.items.values_list("title", flat=True)
    }
    added = 0
    if today_plan:
        for p in today_plan.priorities.all():
            if p.title.strip().lower() not in existing_titles:
                DayPlanItem.objects.create(
                    daily_plan=plan,
                    section=section,
                    title=p.title[:200],
                    completed=p.completed,
                    sort_order=plan.items.count(),
                )
                existing_titles.add(p.title.strip().lower())
                added += 1
    if added:
        messages.success(
            request,
            f"Pulled {added} Big 3 item{'s' if added != 1 else ''} into {section}.",
        )
    return _day_plan_redirect(target_date, horizon)


@login_required
def rollover_day_plan_items(request):
    """Copy unfinished items from the previous day into target_date without deleting history."""
    if request.method != "POST":
        return redirect("daily_alignment:day_plan")
    target_date, horizon, _, _ = _resolve_plan_date(request)
    plan, _ = DailyPlan.objects.get_or_create(
        user=request.user, date=target_date, defaults={"energy_level": "MEDIUM"}
    )
    prev_plan = (
        DailyPlan.objects.filter(user=request.user, date__lt=target_date)
        .prefetch_related("items")
        .order_by("-date")
        .first()
    )
    existing_keys = {
        (
            _clean_section(i.section).lower(),
            i.title.strip().lower(),
            i.time_hint.strip().lower(),
        )
        for i in plan.items.all()
    }
    copied = 0
    if prev_plan:
        for item in prev_plan.items.filter(completed=False):
            sec = _clean_section(item.section)
            key = (sec.lower(), item.title.strip().lower(), item.time_hint.strip().lower())
            if key not in existing_keys:
                DayPlanItem.objects.create(
                    daily_plan=plan,
                    section=sec,
                    title=item.title,
                    time_hint=item.time_hint,
                    completed=False,
                    sort_order=plan.items.count(),
                )
                existing_keys.add(key)
                copied += 1
    if copied:
        messages.success(
            request,
            f"Copied {copied} unfinished item{'s' if copied != 1 else ''} from {prev_plan.date} (history preserved).",
        )
    else:
        messages.info(request, "No new unfinished items to copy.")
    return _day_plan_redirect(target_date, horizon)


@login_required
def save_reflection(request):
    """Save the user's reflection for a given date without mutating DailyPlan."""
    if request.method == "POST":
        raw_date = request.POST.get("target_date") or timezone.localdate().isoformat()
        try:
            target_date = dt_date.fromisoformat(raw_date)
        except ValueError:
            target_date = timezone.localdate()

        reflection_obj, _ = DailyReflection.objects.get_or_create(
            user=request.user, date=target_date
        )
        form = DailyReflectionForm(request.POST, instance=reflection_obj)
        if form.is_valid():
            form.save()
            messages.success(request, "Your reflection has been saved.")
        else:
            messages.error(request, "Please check your reflection and try again.")

        return redirect(
            f"{reverse('daily_alignment:day_plan')}?date={target_date.isoformat()}"
        )

    return redirect("daily_alignment:day_plan")