import random
from datetime import date
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Count, Q, Avg
from django.utils import timezone
from django.urls import reverse
from django.core.paginator import Paginator
from .models import (
    HealingLog,
    UserProfile,
    DailyReminder,
    STAGE_CHOICES,
    TransformationJourney,
    JourneyStage,
    Transformation,
    InsightCapture,
    PatternDiscovery,
    ResponseChoice,
    NextStep,
    GrowthEntry,
    InsightCheck,
    PATTERN_THEMES,
)
from .transformation_engine import analyze_transformation
from .forms import (
    TensionObserverForm,
    AwarenessLensForm,
    BeliefAnchorForm,
    ThoughtAnalyzerForm,
    AlignmentPracticeForm,
    ClarityFlowForm,
    InsightCheckForm,
)


MOTIVATIONAL_QUOTES = [
    "One thing at a time is enough.",
    "Noticing is a useful first step.",
    "You can pause whenever you need to.",
    "Small steps still count.",
    "It is okay to not have an answer yet.",
    "You do not have to figure everything out today.",
    "What you notice matters.",
    "Take the time you need.",
    "You can come back to this later.",
    "Being honest with yourself is enough.",
]

TRANSFORMATION_ORDER = [s[0] for s in STAGE_CHOICES]


def get_or_create_profile(user):
    profile, _ = UserProfile.objects.get_or_create(user=user)
    return profile


def get_active_journey(user):
    return TransformationJourney.objects.filter(
        user=user,
        status="active",
    ).first()


def get_next_stage(current_stage):
    try:
        idx = TRANSFORMATION_ORDER.index(current_stage)
        if idx < len(TRANSFORMATION_ORDER) - 1:
            return TRANSFORMATION_ORDER[idx + 1]
    except ValueError:
        pass
    return None


def get_stage_suggestion(log):
    if log.stage == "thought_analyzer":
        if log.intensity >= 8:
            return "This feels strong. Try: a short walk, some movement, or slow breathing."
        elif log.intensity >= 5:
            return "This feels noticeable. Try: writing it down, or talking to someone you trust."
        else:
            return "This feels mild. Try: a short walk or a glass of water."
    return ""


def advance_journey(journey, log):
    JourneyStage.objects.create(journey=journey, stage=log.stage, log=log)

    next_stage = get_next_stage(log.stage)
    if next_stage:
        journey.current_stage = next_stage
        journey.save()


FORM_MAP = {
    "tension_observer": TensionObserverForm,
    "awareness_lens": AwarenessLensForm,
    "belief_anchor": BeliefAnchorForm,
    "thought_analyzer": ThoughtAnalyzerForm,
    "alignment_practice": AlignmentPracticeForm,
    "clarity_flow": ClarityFlowForm,
}

STAGE_URL_MAP = {
    "tension_observer": "core_healing_path:tension_observer",
    "awareness_lens": "core_healing_path:awareness_lens",
    "belief_anchor": "core_healing_path:belief_anchor",
    "thought_analyzer": "core_healing_path:thought_analyzer",
    "alignment_practice": "core_healing_path:alignment_practice",
    "clarity_flow": "core_healing_path:clarity_flow",
    "insight_check": "core_healing_path:insight_check",
}

HEALING_PROMPTS = {
    "tension_observer": "Tension Observer — What feels difficult right now? Pause and notice what is there before trying to explain it.",
    "awareness_lens": "Awareness Lens — What are you noticing right now? What thoughts are showing up? What are you trying to avoid or control?",
    "belief_anchor": "Belief Anchor — What belief might be influencing this? What assumption are you making? Does this belief still fit?",
    "thought_analyzer": "Thought Analyzer — What thoughts are connected to this? What keeps repeating? How strong does it feel? What evidence supports it? What evidence goes against it?",
    "alignment_practice": "Alignment Practice — What direction feels right? What are you learning? What will you do more of? What will you do less of? What might get in the way?",
    "clarity_flow": "Clarity Flow — What are you learning? What surprised you? What looks different now? What became clearer?",
    "insight_check": "Insight Check — What stands out? Look back at what you wrote. What still stands out? What seems useful to keep?",
}

STAGE_GUIDANCE = {
    "tension_observer": "Tension Observer — Notice before explaining.",
    "awareness_lens": "Awareness Lens — Notice what is there before reacting.",
    "belief_anchor": "Belief Anchor — Understand a belief before changing it.",
    "thought_analyzer": "Thought Analyzer — You do not have to follow every thought.",
    "alignment_practice": "Alignment Practice — You can act even when something feels difficult.",
    "clarity_flow": "Clarity Flow — Understanding becomes clearer when you name it.",
    "insight_check": "Insight Check — Keep what still feels useful.",
}

STAGE_INTRODUCTIONS = {
    "tension_observer": "Tension Observer — Pause before trying to solve anything. Notice what is there first.",
    "awareness_lens": "Awareness Lens — Notice the feeling before you react to it.",
    "belief_anchor": "Belief Anchor — Beliefs shape how you read a situation. Understand the belief first.",
    "thought_analyzer": "Thought Analyzer — Thoughts often show up around something difficult. Not every thought is true. Notice it before following it.",
    "alignment_practice": "Alignment Practice — Act from what you understand, not from reaction.",
    "clarity_flow": "Clarity Flow — Name what you understand and it becomes clearer.",
    "insight_check": "Insight Check — Look back at what you wrote and keep what still feels useful.",
}

TRANSITION_CARDS = {
    "tension_observer": {
        "title": "Tension Observer Complete",
        "message": "You have noticed the tension. Now explore what is happening without judgment.",
        "next_stage": "Awareness Lens",
    },
    "awareness_lens": {
        "title": "Awareness Lens Complete",
        "message": "You have observed the experience clearly. Now discover the beliefs that shape it.",
        "next_stage": "Belief Anchor",
    },
    "belief_anchor": {
        "title": "Belief Anchor Complete",
        "message": "You have discovered your beliefs. Now observe the thoughts that grow around them.",
        "next_stage": "Thought Analyzer",
    },
    "thought_analyzer": {
        "title": "Thought Analyzer Complete",
        "message": "You have observed your thought patterns. Now translate understanding into aligned action.",
        "next_stage": "Alignment Practice",
    },
    "alignment_practice": {
        "title": "Alignment Practice Complete",
        "message": "You have chosen aligned action. Now capture the clarity that has emerged.",
        "next_stage": "Clarity Flow",
    },
    "clarity_flow": {
        "title": "Clarity Flow Complete",
        "message": "You have captured the clarity that emerged. Now review what remains meaningful.",
        "next_stage": "Insight Check",
    },
}


@login_required
def dashboard(request):
    profile = get_or_create_profile(request.user)
    today = date.today()

    total_entries = HealingLog.objects.filter(user=request.user).count()
    stages_used = (
        HealingLog.objects.filter(user=request.user)
        .values_list("stage", flat=True)
        .distinct()
        .count()
    )

    recent_logs = HealingLog.objects.filter(user=request.user)[:5]

    reminders = DailyReminder.objects.filter(user=request.user, date=today)
    reminders_completed = reminders.filter(is_completed=True).count()
    reminders_total = reminders.count() or 7

    quote = random.choice(MOTIVATIONAL_QUOTES)

    stage_stats = {}
    for stage_key, stage_name in STAGE_CHOICES:
        count = HealingLog.objects.filter(user=request.user, stage=stage_key).count()
        avg_intensity = (
            HealingLog.objects.filter(user=request.user, stage=stage_key).aggregate(
                avg=Avg("intensity")
            )["avg"]
            or 0
        )
        stage_stats[stage_key] = {
            "name": stage_name,
            "count": count,
            "avg_intensity": round(avg_intensity, 1),
        }

    intensity_logs = list(
        HealingLog.objects.filter(user=request.user)
        .values("created_at__date")
        .annotate(avg_intensity=Avg("intensity"))
        .order_by("created_at__date")[:14]
    )

    for log in intensity_logs:
        log["avg_intensity_pct"] = min(int((log["avg_intensity"] or 0) * 10), 100)

    active_journey = get_active_journey(request.user)
    completed_journeys = TransformationJourney.objects.filter(
        user=request.user,
        status="completed",
    )[:5]

    # Latest unfinished journey (active or paused) for the info card + auto-resume
    unfinished_journey = (
        TransformationJourney.objects.filter(
            user=request.user,
            status__in=["active", "paused"],
        )
        .order_by("-updated_at", "-started_at")
        .first()
    )
    unfinished_stage_name = (
        dict(STAGE_CHOICES).get(unfinished_journey.current_stage, "")
        if unfinished_journey
        else ""
    )

    # Healing History: previous sessions (completed + paused), newest first
    healing_history = TransformationJourney.objects.filter(
        user=request.user,
        status__in=["completed", "paused"],
    ).order_by("-updated_at", "-started_at")[:20]

    context = {
        "total_entries": total_entries,
        "stages_used": stages_used,
        "recent_logs": recent_logs,
        "reminders_completed": reminders_completed,
        "reminders_total": reminders_total,
        "quote": quote,
        "stage_stats": stage_stats,
        "stage_choices": STAGE_CHOICES,
        "intensity_logs": intensity_logs,
        "active_journey": active_journey,
        "completed_journeys": completed_journeys,
        "unfinished_journey": unfinished_journey,
        "unfinished_stage_name": unfinished_stage_name,
        "healing_history": healing_history,
    }
    return render(request, "core_healing_path/dashboard.html", context)


@login_required
def stage_view(request, stage_key):
    stage_name = dict(STAGE_CHOICES).get(stage_key, stage_key)

    if request.method == "POST":
        form_class = FORM_MAP.get(stage_key)
        if not form_class:
            return redirect("core_healing_path_dashboard")

        form = form_class(request.POST)
        if form.is_valid():
            log = form.save(commit=False)
            log.user = request.user
            log.stage = stage_key
            if stage_key == "awareness_lens":
                log.parent_log_id = request.POST.get("parent_log")
            log.save()

            profile = get_or_create_profile(request.user)

            if stage_key == "tension_observer":
                journey = TransformationJourney.objects.create(
                    user=request.user,
                    tension_log=log,
                    current_stage=stage_key,
                    status="active",
                )
                JourneyStage.objects.create(journey=journey, stage=stage_key, log=log)
                advance_journey(journey, log)
                next_stage = get_next_stage(stage_key)
                if next_stage:
                    return redirect(
                        reverse(STAGE_URL_MAP[next_stage]) + f"?tension_log_id={log.id}"
                    )
                return redirect("core_healing_path_dashboard")
            else:
                active_journey = get_active_journey(request.user)
                if active_journey and active_journey.current_stage == stage_key:
                    advance_journey(active_journey, log)

                next_stage = get_next_stage(stage_key)
                if next_stage:
                    return redirect(reverse(STAGE_URL_MAP[next_stage]))
                return redirect("core_healing_path_dashboard")
    else:
        form_class = FORM_MAP.get(stage_key, TensionObserverForm)
        form = form_class(initial={"stage": stage_key})

    logs = HealingLog.objects.filter(user=request.user, stage=stage_key)[:20]
    suggestion = ""
    if stage_key == "thought_analyzer" and logs:
        suggestion = get_stage_suggestion(logs[0])

    tension_log = None
    if stage_key == "awareness_lens":
        tension_log_id = request.GET.get("tension_log_id")
        if tension_log_id:
            tension_log = HealingLog.objects.filter(
                id=tension_log_id, user=request.user, stage="tension_observer"
            ).first()

    context = {
        "stage_key": stage_key,
        "stage_name": stage_name,
        "healing_prompt": HEALING_PROMPTS.get(stage_key, ""),
        "stage_guidance": STAGE_GUIDANCE.get(stage_key, ""),
        "stage_introduction": STAGE_INTRODUCTIONS.get(stage_key, ""),
        "transition_card": TRANSITION_CARDS.get(stage_key),
        "form": form,
        "logs": logs,
        "suggestion": suggestion,
        "stage_choices": STAGE_CHOICES,
        "current_stage_index": TRANSFORMATION_ORDER.index(stage_key),
        "total_stages": len(TRANSFORMATION_ORDER),
        "next_stage_url": STAGE_URL_MAP.get(get_next_stage(stage_key))
        if get_next_stage(stage_key)
        else None,
        "tension_log": tension_log,
    }
    return render(request, f"core_healing_path/stage_{stage_key}.html", context)


DEFAULT_SESSION_INSIGHTS = [
    "Thoughts often contain assumptions.",
    "Writing helps preserve ideas.",
    "Observation can increase clarity.",
    "Awareness supports intentional action.",
    "Reflection helps identify patterns.",
]


def gather_session_insights(user):
    """Collect understandings from previous stages as suggestions only."""
    insights = []

    clarity = (
        HealingLog.objects.filter(user=user, stage="clarity_flow")
        .order_by("-created_at")
        .first()
    )
    if clarity:
        for field in ("understanding", "clarity_statement", "remember_later"):
            value = (getattr(clarity, field, "") or "").strip()
            if value:
                insights.append(value)

    alignment = (
        HealingLog.objects.filter(user=user, stage="alignment_practice")
        .order_by("-created_at")
        .first()
    )
    if alignment and (alignment.entry or "").strip():
        insights.append(alignment.entry.strip())

    deduped = []
    for item in insights:
        if item not in deduped:
            deduped.append(item)

    if not deduped:
        deduped = list(DEFAULT_SESSION_INSIGHTS)

    return deduped[:6]


@login_required
def insight_check(request):
    stage_key = "insight_check"
    stage_name = dict(STAGE_CHOICES).get(stage_key, "Insight Check")
    saved_insight = None

    if request.method == "POST":
        form = InsightCheckForm(request.POST)
        if form.is_valid():
            insight = form.save(commit=False)
            insight.user = request.user
            insight.save()

            active_journey = get_active_journey(request.user)
            if active_journey:
                active_journey.current_stage = stage_key
                active_journey.status = "completed"
                active_journey.completed_at = timezone.now()
                active_journey.save()

            messages.success(request, "Insight Check saved.")
            return redirect("core_healing_path:insight_check")
    else:
        form = InsightCheckForm()
        if request.GET.get("saved") == "1":
            saved_insight = (
                InsightCheck.objects.filter(user=request.user)
                .order_by("-created_at")
                .first()
            )

    context = {
        "stage_key": stage_key,
        "stage_name": stage_name,
        "healing_prompt": HEALING_PROMPTS.get(stage_key, ""),
        "stage_guidance": STAGE_GUIDANCE.get(stage_key, ""),
        "stage_introduction": STAGE_INTRODUCTIONS.get(stage_key, ""),
        "form": form,
        "session_insights": gather_session_insights(request.user),
        "saved_insight": saved_insight,
        "stage_choices": STAGE_CHOICES,
        "current_stage_index": TRANSFORMATION_ORDER.index(stage_key),
        "total_stages": len(TRANSFORMATION_ORDER),
    }
    return render(request, "core_healing_path/stage_insight_check.html", context)


@login_required
def log_trigger(request):
    if request.method == "POST":
        form = TensionObserverForm(request.POST)
        if form.is_valid():
            log = form.save(commit=False)
            log.user = request.user
            log.stage = "tension_observer"
            log.save()
            return redirect(
                reverse("core_healing_path:awareness_lens")
                + f"?tension_log_id={log.id}"
            )
    else:
        form = TensionObserverForm(initial={"stage": "tension_observer"})
    return render(request, "core_healing_path/log_trigger.html", {"form": form})


@login_required
def log_tension_and_redirect(request):
    if request.method == "POST":
        log = HealingLog.objects.create(
            user=request.user,
            stage="tension_observer",
            entry=request.POST.get("observation", ""),
            intensity=request.POST.get("intensity", 5),
            trigger=request.POST.get("trigger", ""),
        )
        return redirect(
            reverse("core_healing_path:awareness_lens") + f"?tension_log_id={log.id}"
        )
    return render(request, "core_healing_path/stage_tension_observer.html")


@login_required
def save_awareness_and_redirect(request):
    if request.method == "POST":
        form = AwarenessLensForm(request.POST)
        if form.is_valid():
            log = form.save(commit=False)
            log.user = request.user
            log.stage = "awareness_lens"
            log.parent_log_id = request.POST.get("parent_log")
            log.save()
            return redirect("core_healing_path:belief_anchor")
    else:
        form = AwarenessLensForm()

    tension_log = None
    tension_log_id = request.GET.get("tension_log_id")
    if tension_log_id:
        tension_log = HealingLog.objects.filter(
            id=tension_log_id, user=request.user, stage="tension_observer"
        ).first()

    return render(
        request,
        "core_healing_path/stage_awareness_lens.html",
        {"form": form, "tension_log": tension_log},
    )


@login_required
def start_healing_flow(request):
    """Single entry point. Auto-resumes the latest unfinished journey,
    otherwise starts a fresh one from the beginning."""
    unfinished = (
        TransformationJourney.objects.filter(
            user=request.user,
            status__in=["active", "paused"],
        )
        .order_by("-updated_at", "-started_at")
        .first()
    )
    if unfinished:
        url_name = STAGE_URL_MAP.get(unfinished.current_stage)
        if url_name:
            return redirect(url_name)
    return redirect("core_healing_path:tension_observer")


@login_required
def choose_stage(request):
    """Choose a specific stage directly."""
    context = {
        "stage_choices": STAGE_CHOICES,
    }
    return render(request, "core_healing_path/choose_stage.html", context)


@login_required
def healing_session_choice(request):
    """Ask user if they want to start new or continue where they left off."""
    active_journey = get_active_journey(request.user)
    context = {
        "active_journey": active_journey,
    }
    return render(request, "core_healing_path/healing_session_choice.html", context)


@login_required
def start_new_session(request):
    """Start a new healing session."""
    # Mark any existing active journeys as paused to allow starting fresh
    TransformationJourney.objects.filter(user=request.user, status="active").update(
        status="paused"
    )
    return redirect("core_healing_path:tension_observer")


@login_required
def continue_session(request):
    """Continue where user left off."""
    active_journey = get_active_journey(request.user)
    if active_journey:
        stage_url_map = {
            "tension_observer": "core_healing_path:tension_observer",
            "awareness_lens": "core_healing_path:awareness_lens",
            "belief_anchor": "core_healing_path:belief_anchor",
            "thought_analyzer": "core_healing_path:thought_analyzer",
            "alignment_practice": "core_healing_path:alignment_practice",
            "clarity_flow": "core_healing_path:clarity_flow",
            "insight_check": "core_healing_path:insight_check",
        }
        url_name = stage_url_map.get(active_journey.current_stage)
        if url_name:
            return redirect(url_name)
    return redirect("core_healing_path:tension_observer")


@login_required
def toggle_reminder(request):
    if request.method == "POST":
        today = date.today()
        reminder, created = DailyReminder.objects.get_or_create(
            user=request.user,
            reminder_text="Daily Healing Practice",
            date=today,
        )
        reminder.is_completed = not reminder.is_completed
        reminder.save()
    return redirect("core_healing_path_dashboard")


@login_required
def journeys(request):
    active_journeys = TransformationJourney.objects.filter(
        user=request.user,
        status="active",
    )
    completed_journeys = TransformationJourney.objects.filter(
        user=request.user,
        status="completed",
    )
    context = {
        "active_journeys": active_journeys,
        "completed_journeys": completed_journeys,
    }
    return render(request, "core_healing_path/journeys.html", context)


@login_required
def journey_detail(request, journey_id):
    journey = get_object_or_404(TransformationJourney, id=journey_id, user=request.user)
    journey_stages = journey.stages.all().select_related("log")
    stage_progress = []
    for stage_key, stage_name in STAGE_CHOICES:
        stage_log = next(
            (js.log for js in journey_stages if js.stage == stage_key),
            None,
        )
        stage_progress.append(
            {
                "key": stage_key,
                "name": stage_name,
                "completed": stage_log is not None,
                "log": stage_log,
            }
        )

    context = {
        "journey": journey,
        "journey_stages": journey_stages,
        "stage_progress": stage_progress,
    }
    return render(request, "core_healing_path/journey_detail.html", context)


@login_required
def log_tension(request):
    if request.method == "POST":
        log = HealingLog.objects.create(
            user=request.user,
            stage="tension_observer",
            entry=request.POST.get("tension_text", ""),
            intensity=request.POST.get("intensity", 5),
            trigger=request.POST.get("trigger", ""),
            body_location=request.POST.get("body_location", ""),
            observation_response=request.POST.get("observation_response", ""),
        )
        transformation, _ = Transformation.objects.get_or_create(
            user=request.user, status="active"
        )
        transformation.tension = log
        transformation.save()
        return redirect("core_healing_path:awareness_lens")
    return render(request, "core_healing_path/stage_tension_observer.html")


@login_required
def log_awareness(request):
    if request.method == "POST":
        log = HealingLog.objects.create(
            user=request.user,
            stage="awareness_lens",
            entry=request.POST.get("awareness_text", ""),
            intensity=request.POST.get("intensity", 5),
            trigger=request.POST.get("trigger", ""),
            awareness_type=request.POST.get("awareness_type", ""),
            parent_log_id=request.POST.get("parent_log"),
        )
        transformation = Transformation.objects.filter(
            user=request.user, status="active"
        ).first()
        if transformation:
            transformation.awareness = log
            transformation.save()
        return redirect("core_healing_path:belief_anchor")
    return render(request, "core_healing_path/stage_awareness_lens.html")


@login_required
def log_belief_anchor(request):
    if request.method == "POST":
        log = HealingLog.objects.create(
            user=request.user,
            stage="belief_anchor",
            entry=request.POST.get("limiting_belief", ""),
            custom_affirmation=request.POST.get("affirmation", ""),
            reframe=request.POST.get("reframe", ""),
        )
        transformation = Transformation.objects.filter(
            user=request.user, status="active"
        ).first()
        if transformation:
            transformation.belief = log
            transformation.save()
        return redirect("core_healing_path:thought_analyzer")
    return render(request, "core_healing_path/stage_belief_anchor.html")


@login_required
def log_thought(request):
    if request.method == "POST":
        log = HealingLog.objects.create(
            user=request.user,
            stage="thought_analyzer",
            entry=request.POST.get("thought", ""),
            intensity=request.POST.get("intensity", 5),
            thought_pattern_type=request.POST.get("thought_pattern_type", ""),
            thought_value=request.POST.get("thought_value", ""),
        )
        transformation = Transformation.objects.filter(
            user=request.user, status="active"
        ).first()
        if transformation:
            transformation.thought = log
            transformation.save()
        return redirect("core_healing_path:alignment_practice")
    return render(request, "core_healing_path/stage_thought_analyzer.html")


@login_required
def log_alignment_practice(request):
    if request.method == "POST":
        log = HealingLog.objects.create(
            user=request.user,
            stage="alignment_practice",
            entry=request.POST.get("understanding", ""),
            alignment_action=request.POST.get("alignment_action", ""),
            stop_action=request.POST.get("stop_action", ""),
            continue_action=request.POST.get("continue_action", ""),
            awareness_practice=request.POST.get("awareness_practice", ""),
            challenge_situation=request.POST.get("challenge_situation", ""),
            response_plan=request.POST.get("response_plan", ""),
        )
        transformation = Transformation.objects.filter(
            user=request.user, status="active"
        ).first()
        if transformation:
            transformation.alignment_practice = log
            transformation.save()
        return redirect("core_healing_path:clarity_flow")
    return render(request, "core_healing_path/stage_alignment_practice.html")


@login_required
def log_celebration(request):
    if request.method == "POST":
        log = HealingLog.objects.create(
            user=request.user,
            stage="clarity_flow",
            entry=request.POST.get("understanding", ""),
            understanding=request.POST.get("understanding", ""),
            surprise=request.POST.get("surprise", ""),
            perspective_shift=request.POST.get("perspective_shift", ""),
            illusion_released=request.POST.get("illusion_released", ""),
            clarity_statement=request.POST.get("clarity_statement", ""),
            remember_later=request.POST.get("remember_later", ""),
            gratitude=request.POST.get("gratitude", ""),
        )
        transformation = Transformation.objects.filter(
            user=request.user, status="active"
        ).first()
        if transformation:
            transformation.celebration = log
            transformation.status = "finished"
            transformation.finished_at = timezone.now()
            transformation.save()

            # Trigger automatic transformation analysis
            if transformation.stages_completed >= 3:
                analyze_transformation(transformation)
        return redirect("core_healing_path:transformation_log")
    return render(request, "core_healing_path/stage_clarity_flow.html")


@login_required
def transformation_log(request):
    transformations_queryset = Transformation.objects.filter(
        user=request.user
    ).order_by("-started_at")

    # Trigger on-demand analysis for finished transformations without analysis
    for t in transformations_queryset.filter(
        status="finished", auto_analyzed_at__isnull=True
    ):
        if t.stages_completed >= 3:
            analyze_transformation(t)

    paginator = Paginator(transformations_queryset, 15)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    return render(
        request,
        "core_healing_path/transformation_log.html",
        {
            "transformations": page_obj.object_list,
            "page_obj": page_obj,
            "is_paginated": page_obj.has_other_pages(),
        },
    )


@login_required
def view_entry(request, entry_id, stage, template_name):
    entry = get_object_or_404(HealingLog, id=entry_id, user=request.user, stage=stage)
    if request.method == "POST":
        for field in request.POST:
            if hasattr(entry, field):
                setattr(entry, field, request.POST.get(field))
        entry.save()
        return redirect("core_healing_path:transformation_log")
    return render(request, template_name, {"entry": entry, "logs": [entry]})


@login_required
def edit_tension(request, entry_id):
    return view_entry(
        request,
        entry_id,
        "tension_observer",
        "core_healing_path/stage_tension_observer.html",
    )


@login_required
def edit_awareness(request, entry_id):
    return view_entry(
        request,
        entry_id,
        "awareness_lens",
        "core_healing_path/stage_awareness_lens.html",
    )


@login_required
def edit_belief_anchor(request, entry_id):
    return view_entry(
        request, entry_id, "belief_anchor", "core_healing_path/stage_belief_anchor.html"
    )


@login_required
def edit_thought(request, entry_id):
    return view_entry(
        request,
        entry_id,
        "thought_analyzer",
        "core_healing_path/stage_thought_analyzer.html",
    )


@login_required
def edit_alignment_practice(request, entry_id):
    return view_entry(
        request,
        entry_id,
        "alignment_practice",
        "core_healing_path/stage_alignment_practice.html",
    )


@login_required
def edit_celebration(request, entry_id):
    return view_entry(
        request, entry_id, "clarity_flow", "core_healing_path/stage_clarity_flow.html"
    )


@login_required
def view_transformation(request, transformation_id):
    transformation = get_object_or_404(
        Transformation, id=transformation_id, user=request.user
    )

    # Prepare reflection summary data
    reflection_summary = None
    if transformation.status == "finished":
        tension = transformation.tension
        awareness = transformation.awareness
        belief = transformation.belief
        thought = transformation.thought
        faith = transformation.faith
        celebration = transformation.celebration

        reflection_summary = {
            "trigger": tension.trigger if tension else "—",
            "intensity": tension.intensity if tension else "—",
            "clarity_insight": celebration.entry if celebration else "—",
            "reframe": belief.reframe if belief else "—",
            "generated_summary": transformation.transformation_summary or "—",
            "type": transformation.get_transformation_type_display()
            if transformation.transformation_type
            else "—",
            "timestamp": transformation.finished_at or transformation.started_at,
        }

    return render(
        request,
        "core_healing_path/view_transformation.html",
        {"transformation": transformation, "reflection_summary": reflection_summary},
    )


@login_required
def edit_transformation(request, transformation_id):
    transformation = get_object_or_404(
        Transformation, id=transformation_id, user=request.user
    )
    if request.method == "POST":
        # Check if user wants to re-analyze
        if request.POST.get("action") == "reanalyze":
            if transformation.stages_completed >= 3:
                analyze_transformation(transformation)
        else:
            transformation.finished_at = timezone.now()
            transformation.status = "finished"
            transformation.save()
        return redirect("core_healing_path:transformation_log")
    return render(
        request,
        "core_healing_path/edit_transformation.html",
        {"transformation": transformation},
    )
