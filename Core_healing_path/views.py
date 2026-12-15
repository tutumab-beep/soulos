import random
import re
from collections import Counter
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


# Simplified journey: exactly 1 core question + 1 optional deep-dive per stage.
SIMPLE_STAGES = {
    "tension_observer": {
        "label": "Tension Observer", "purpose": "Notice before explaining.",
        "core_question": "What feels difficult right now?",
        "optional_question": "What happens when you simply notice it?",
        "quick_options": ["Mind", "Body", "Relationships", "Family", "Work", "Career", "Money", "Health", "Future", "Decision", "Habit", "Identity", "Other"],
        "intensity_label": "How intense does this feel right now?",
        "optional_field": "observation_response",
    },
    "awareness_lens": {
        "label": "Awareness Lens", "purpose": "Notice what is present.",
        "core_question": "What do you notice right now?",
        "type_label": "What kind of awareness is this?",
        "type_options": ["Thought", "Emotion", "Sensation", "Memory", "Urge", "Belief", "Other"],
        "intensity_label": "How noticeable is this right now?",
        "optional_question": "What stands out the most?",
        "optional_field": "observation_response",
    },
    "belief_anchor": {
        "label": "Belief Anchor", "purpose": "Reveal underlying assumptions.",
        "core_question": "What belief might be influencing this situation?",
        "intensity_label": "How strongly do you believe this?",
        "optional_question": "What would change if you questioned that belief?",
        "optional_field": "reframe",
    },
    "thought_analyzer": {
        "label": "Thought Analyzer", "purpose": "Observe thoughts without becoming them.",
        "core_question": "What thought keeps showing up?",
        "type_label": "How would you describe this thought?",
        "type_options": ["Helpful", "Neutral", "Limiting", "Unknown"],
        "intensity_label": "How strong is this thought?",
        "optional_question": "Do you believe it completely?",
        "optional_field": "clarity_notes",
    },
    "alignment_practice": {
        "label": "Alignment Practice", "purpose": "Move from awareness to action.",
        "core_question": "What action feels most aligned now?",
        "intensity_label": "How likely are you to do this?",
        "optional_question": "What might get in the way?",
        "optional_field": "challenge_situation",
    },
    "clarity_flow": {
        "label": "Clarity Flow", "purpose": "Capture emerging understanding.",
        "core_question": "What are you learning?",
        "intensity_label": "How clear does this feel now?",
        "optional_question": "What surprised you?",
        "optional_field": "surprise",
    },
}


def _create_simple_log(user, stage_key, core, optional="", quick="", type_value="", intensity=5):
    cfg = SIMPLE_STAGES[stage_key]
    try:
        intensity = max(0, min(10, int(intensity)))
    except (TypeError, ValueError):
        intensity = 5
    kwargs = {"user": user, "stage": stage_key, "entry": core, "intensity": intensity}
    field = cfg["optional_field"]
    kwargs[field] = optional[:255] if field == "challenge_situation" else optional
    if stage_key == "tension_observer":
        kwargs["trigger"] = quick
    elif stage_key == "belief_anchor":
        kwargs["limiting_belief"] = core[:255]
    elif stage_key == "alignment_practice":
        kwargs["alignment_action"] = core[:255]
    elif stage_key == "clarity_flow":
        kwargs["understanding"] = core
    if stage_key == "awareness_lens":
        kwargs["awareness_type"] = type_value.lower()[:20]
    elif stage_key == "thought_analyzer":
        kwargs["thought_value"] = type_value
    return HealingLog.objects.create(**kwargs)


def get_session_summary(user):
    def latest(stage):
        return HealingLog.objects.filter(user=user, stage=stage).order_by("-created_at").first()
    def pick(log, *fields):
        if not log:
            return ""
        for f in fields:
            v = (getattr(log, f, "") or "").strip()
            if v:
                return v
        return (log.entry or "").strip()
    insight = InsightCheck.objects.filter(user=user).order_by("-created_at").first()
    insight_text = ""
    if insight:
        insight_text = (insight.key_understanding or "").strip() or (insight.personal_principle or "").strip()
    if not insight_text:
        insight_text = pick(latest("clarity_flow"), "understanding", "clarity_statement", "entry")
    tension_log = latest("tension_observer")
    awareness_log = latest("awareness_lens")
    return {
        "category": (tension_log.trigger or "").strip() if tension_log else "",
        "awareness_type": (awareness_log.awareness_type or "").strip() if awareness_log else "",
        "tension": pick(latest("tension_observer"), "entry", "trigger"),
        "belief": pick(latest("belief_anchor"), "limiting_belief", "entry"),
        "thought": pick(latest("thought_analyzer"), "entry"),
        "action": pick(latest("alignment_practice"), "alignment_action", "entry"),
        "insight": insight_text,
    }


def format_healing_reflection(summary, on=None):
    from datetime import date as _date
    when = (on or _date.today()).strftime("%d %B %Y")
    return ("Core Healing Reflection\n\n"
            "Date: " + when + "\n\n"
            "Category: " + summary.get("category", "") + "\n\n"
            "Tension:\n" + summary["tension"] + "\n\n"
            "Awareness Type: " + summary.get("awareness_type", "") + "\n\n"
            "Belief:\n" + summary["belief"] + "\n\n"
            "Thought:\n" + summary["thought"] + "\n\n"
            "Action:\n" + summary["action"] + "\n\n"
            "Insight:\n" + summary["insight"] + "\n")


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
    """Simplified stage: 1 core question + 1 optional deep dive + Save & Continue."""
    if stage_key not in SIMPLE_STAGES:
        return redirect("core_healing_path:dashboard")
    if request.method == "POST":
        core = (request.POST.get("core_answer") or "").strip()
        optional = (request.POST.get("optional_answer") or "").strip()
        quick = (request.POST.get("quick_option") or "").strip()
        if not core:
            messages.error(request, "Please answer the core question to continue.")
            return redirect(reverse(STAGE_URL_MAP[stage_key]))
        log = _create_simple_log(request.user, stage_key, core, optional, quick,
                                 type_value=(request.POST.get("type_value") or "").strip(),
                                 intensity=request.POST.get("intensity", 5))
        if stage_key == "tension_observer":
            journey = TransformationJourney.objects.create(
                user=request.user, tension_log=log, current_stage=stage_key, status="active")
            advance_journey(journey, log)
        else:
            active_journey = get_active_journey(request.user)
            if active_journey:
                advance_journey(active_journey, log)
        next_stage = get_next_stage(stage_key)
        if next_stage:
            return redirect(reverse(STAGE_URL_MAP[next_stage]))
        return redirect("core_healing_path:insight_check")
    tension_log = None
    if stage_key == "awareness_lens" and request.GET.get("tension_log_id"):
        tension_log = HealingLog.objects.filter(
            id=request.GET["tension_log_id"], user=request.user, stage="tension_observer").first()
    context = {
        "stage_key": stage_key,
        "stage_name": SIMPLE_STAGES[stage_key]["label"],
        "simple": SIMPLE_STAGES[stage_key],
        "stage_guidance": SIMPLE_STAGES[stage_key]["purpose"],
        "healing_prompt": SIMPLE_STAGES[stage_key]["core_question"],
        "stage_choices": STAGE_CHOICES,
        "current_stage_index": TRANSFORMATION_ORDER.index(stage_key),
        "total_stages": len(TRANSFORMATION_ORDER),
        "tension_log": tension_log,
    }
    return render(request, "core_healing_path/stage_simple.html", context)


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
    """Simplified final stage: 1 core question + 1 optional takeaway."""
    if request.method == "POST":
        core = (request.POST.get("core_answer") or "").strip()
        optional = (request.POST.get("optional_answer") or "").strip()
        if not core:
            messages.error(request, "Please share the most important insight to continue.")
            return redirect("core_healing_path:insight_check")
        try:
            meaningfulness = max(0, min(10, int(request.POST.get("intensity", 5))))
        except (TypeError, ValueError):
            meaningfulness = 5
        InsightCheck.objects.create(user=request.user, key_understanding=core,
                                    personal_principle=optional, meaningfulness=meaningfulness)
        active_journey = get_active_journey(request.user)
        if active_journey:
            active_journey.current_stage = "insight_check"
            active_journey.status = "completed"
            active_journey.completed_at = timezone.now()
            active_journey.save()
        return redirect("core_healing_path:session_summary")
    context = {
        "stage_key": "insight_check", "stage_name": "Insight Check",
        "stage_choices": STAGE_CHOICES,
        "current_stage_index": TRANSFORMATION_ORDER.index("insight_check"),
        "total_stages": len(TRANSFORMATION_ORDER),
    }
    return render(request, "core_healing_path/stage_insight_check.html", context)


@login_required
def session_summary(request):
    return render(request, "core_healing_path/session_summary.html",
                  {"summary": get_session_summary(request.user), "saved": request.GET.get("saved") == "1"})


@login_required
def save_to_soullog(request):
    if request.method != "POST":
        return redirect("core_healing_path:session_summary")
    from soullog.models import SoulLog as SoulLogEntry
    SoulLogEntry.objects.create(
        user=request.user, content=format_healing_reflection(get_session_summary(request.user)),
        entry_type="REFLECTION", source_module="core_healing_path", source_record="summary",
        tags="core-healing-path")
    messages.success(request, "Saved to SoulLog.")
    return redirect("core_healing_path:session_summary")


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


# ════════════════════════════════════════════════════════════════════
# REFLECTION VAULT / HEALING REFLECTION ARCHIVE
# ════════════════════════════════════════════════════════════════════


@login_required
def reflection_vault(request):
    """Main Reflection Vault page - lists all completed healing sessions."""
    view_mode = request.GET.get(
        "view", "sessions"
    )  # sessions, insights, beliefs, clarity, search, analytics
    query = request.GET.get("q", "").strip()
    stage_filter = request.GET.get("stage", "")
    date_from = request.GET.get("date_from", "")
    date_to = request.GET.get("date_to", "")

    # Base queryset: completed TransformationJourney instances
    journeys_qs = (
        TransformationJourney.objects.filter(
            user=request.user,
            status__in=["completed", "paused"],
        )
        .select_related("tension_log")
        .prefetch_related("stages__log")
        .order_by("-started_at")
    )

    # Apply filters
    if query:
        journeys_qs = journeys_qs.filter(
            Q(tension_log__entry__icontains=query)
            | Q(tension_log__trigger__icontains=query)
            | Q(stages__log__entry__icontains=query)
            | Q(stages__log__limiting_belief__icontains=query)
            | Q(stages__log__reframe__icontains=query)
            | Q(stages__log__clarity_statement__icontains=query)
            | Q(stages__log__understanding__icontains=query)
        ).distinct()

    if stage_filter:
        journeys_qs = journeys_qs.filter(stages__stage=stage_filter)

    if date_from:
        journeys_qs = journeys_qs.filter(started_at__date__gte=date_from)

    if date_to:
        journeys_qs = journeys_qs.filter(started_at__date__lte=date_to)

    paginator = Paginator(journeys_qs, 12)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    # Get all stages for filter dropdown
    stages = STAGE_CHOICES

    context = {
        "page_obj": page_obj,
        "journeys": page_obj.object_list,
        "view_mode": view_mode,
        "query": query,
        "stage_filter": stage_filter,
        "date_from": date_from,
        "date_to": date_to,
        "stages": stages,
        "total_sessions": journeys_qs.count(),
    }
    return render(request, "core_healing_path/reflection_vault.html", context)


@login_required
def reflection_vault_detail(request, journey_id):
    """View full session detail - all stages with all fields."""
    journey = get_object_or_404(
        TransformationJourney.objects.prefetch_related("stages__log"),
        id=journey_id,
        user=request.user,
    )

    # Build stage data with full log details
    stage_data = {}
    for stage_key, stage_name in STAGE_CHOICES:
        stage_log = next(
            (js.log for js in journey.stages.all() if js.stage == stage_key), None
        )
        if stage_log:
            stage_data[stage_key] = {
                "name": stage_name,
                "log": stage_log,
                "completed_at": next(
                    (
                        js.completed_at
                        for js in journey.stages.all()
                        if js.stage == stage_key
                    ),
                    None,
                ),
            }

    context = {
        "journey": journey,
        "stage_data": stage_data,
        "stages": STAGE_CHOICES,
    }
    return render(request, "core_healing_path/reflection_vault_detail.html", context)


@login_required
def reflection_vault_by_stage(request, stage_key):
    """View all entries for a specific stage across all sessions."""
    stage_name = dict(STAGE_CHOICES).get(stage_key, stage_key)

    # Get all logs for this stage from completed journeys
    journey_ids = TransformationJourney.objects.filter(
        user=request.user,
        status__in=["completed", "paused"],
    ).values_list("id", flat=True)

    logs = (
        HealingLog.objects.filter(
            journey_stages__journey_id__in=journey_ids,
            stage=stage_key,
        )
        .select_related("daily_plan")
        .order_by("-created_at")
    )

    # Also include Transformation model entries for this stage
    transformation_logs = []
    if stage_key == "tension_observer":
        transformation_logs = (
            Transformation.objects.filter(user=request.user, status="finished")
            .select_related("tension")
            .values_list("tension", flat=True)
        )
    elif stage_key == "awareness_lens":
        transformation_logs = (
            Transformation.objects.filter(user=request.user, status="finished")
            .select_related("awareness")
            .values_list("awareness", flat=True)
        )
    elif stage_key == "belief_anchor":
        transformation_logs = (
            Transformation.objects.filter(user=request.user, status="finished")
            .select_related("belief")
            .values_list("belief", flat=True)
        )
    elif stage_key == "thought_analyzer":
        transformation_logs = (
            Transformation.objects.filter(user=request.user, status="finished")
            .select_related("thought")
            .values_list("thought", flat=True)
        )
    elif stage_key == "alignment_practice":
        transformation_logs = (
            Transformation.objects.filter(user=request.user, status="finished")
            .select_related("alignment_practice")
            .values_list("alignment_practice", flat=True)
        )
    elif stage_key == "clarity_flow":
        transformation_logs = (
            Transformation.objects.filter(user=request.user, status="finished")
            .select_related("celebration")
            .values_list("celebration", flat=True)
        )

    # Combine and deduplicate
    combined_logs = list(logs)
    if transformation_logs:
        trans_logs = HealingLog.objects.filter(id__in=transformation_logs)
        combined_logs.extend(trans_logs)

    # Deduplicate by ID while preserving order
    seen = set()
    unique_logs = []
    for log in combined_logs:
        if log.id not in seen:
            seen.add(log.id)
            unique_logs.append(log)

    # Sort by created_at descending
    unique_logs.sort(key=lambda x: x.created_at, reverse=True)

    paginator = Paginator(unique_logs, 20)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    context = {
        "stage_key": stage_key,
        "stage_name": stage_name,
        "logs": page_obj.object_list,
        "page_obj": page_obj,
        "total_entries": len(unique_logs),
        "stages": STAGE_CHOICES,
    }
    return render(request, "core_healing_path/reflection_vault_by_stage.html", context)


@login_required
def reflection_vault_insights(request):
    """View all insights/clarity statements across sessions."""
    journey_ids = TransformationJourney.objects.filter(
        user=request.user,
        status__in=["completed", "paused"],
    ).values_list("id", flat=True)

    # Get clarity_flow logs
    clarity_logs = HealingLog.objects.filter(
        journey_stages__journey_id__in=journey_ids,
        stage="clarity_flow",
    ).order_by("-created_at")

    # Get Transformation celebration logs
    trans_clarity_ids = Transformation.objects.filter(
        user=request.user, status="finished"
    ).values_list("celebration_id", flat=True)

    # Get InsightCheck entries
    insight_checks = InsightCheck.objects.filter(user=request.user).order_by(
        "-created_at"
    )

    # Get GrowthEntry entries
    growth_entries = GrowthEntry.objects.filter(user=request.user).order_by(
        "-created_at"
    )

    paginator = Paginator(clarity_logs, 20)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    context = {
        "clarity_logs": page_obj.object_list,
        "page_obj": page_obj,
        "insight_checks": insight_checks[:20],
        "growth_entries": growth_entries[:20],
        "total_clarity": clarity_logs.count(),
        "stages": STAGE_CHOICES,
    }
    return render(request, "core_healing_path/reflection_vault_insights.html", context)


@login_required
def reflection_vault_beliefs(request):
    """View all beliefs/reframes across sessions."""
    journey_ids = TransformationJourney.objects.filter(
        user=request.user,
        status__in=["completed", "paused"],
    ).values_list("id", flat=True)

    # Get belief_anchor logs
    belief_logs = HealingLog.objects.filter(
        journey_stages__journey_id__in=journey_ids,
        stage="belief_anchor",
    ).order_by("-created_at")

    # Get Transformation belief logs
    trans_belief_ids = Transformation.objects.filter(
        user=request.user, status="finished"
    ).values_list("belief_id", flat=True)

    # Combine
    combined = list(belief_logs)
    if trans_belief_ids:
        trans_logs = HealingLog.objects.filter(id__in=trans_belief_ids)
        combined.extend(trans_logs)

    # Deduplicate
    seen = set()
    unique_logs = []
    for log in combined:
        if log.id not in seen:
            seen.add(log.id)
            unique_logs.append(log)

    unique_logs.sort(key=lambda x: x.created_at, reverse=True)

    paginator = Paginator(unique_logs, 20)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    context = {
        "belief_logs": page_obj.object_list,
        "page_obj": page_obj,
        "total_beliefs": len(unique_logs),
        "stages": STAGE_CHOICES,
    }
    return render(request, "core_healing_path/reflection_vault_beliefs.html", context)


@login_required
def reflection_vault_clarity(request):
    """View all clarity statements across sessions."""
    journey_ids = TransformationJourney.objects.filter(
        user=request.user,
        status__in=["completed", "paused"],
    ).values_list("id", flat=True)

    clarity_logs = (
        HealingLog.objects.filter(
            journey_stages__journey_id__in=journey_ids,
            stage="clarity_flow",
        )
        .exclude(clarity_statement="")
        .order_by("-created_at")
    )

    trans_clarity_ids = Transformation.objects.filter(
        user=request.user, status="finished"
    ).values_list("celebration_id", flat=True)

    combined = list(clarity_logs)
    if trans_clarity_ids:
        trans_logs = HealingLog.objects.filter(id__in=trans_clarity_ids).exclude(
            clarity_statement=""
        )
        combined.extend(trans_logs)

    seen = set()
    unique_logs = []
    for log in combined:
        if log.id not in seen:
            seen.add(log.id)
            unique_logs.append(log)

    unique_logs.sort(key=lambda x: x.created_at, reverse=True)

    paginator = Paginator(unique_logs, 20)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    context = {
        "clarity_logs": page_obj.object_list,
        "page_obj": page_obj,
        "total_clarity": len(unique_logs),
        "stages": STAGE_CHOICES,
    }
    return render(request, "core_healing_path/reflection_vault_clarity.html", context)


@login_required
def reflection_vault_search(request):
    """Full-text search across all healing session content."""
    query = request.GET.get("q", "").strip()
    results = []

    if query:
        journey_ids = TransformationJourney.objects.filter(
            user=request.user,
            status__in=["completed", "paused"],
        ).values_list("id", flat=True)

        # Search HealingLog entries
        logs = (
            HealingLog.objects.filter(journey_stages__journey_id__in=journey_ids)
            .filter(
                Q(entry__icontains=query)
                | Q(trigger__icontains=query)
                | Q(limiting_belief__icontains=query)
                | Q(reframe__icontains=query)
                | Q(custom_affirmation__icontains=query)
                | Q(clarity_statement__icontains=query)
                | Q(understanding__icontains=query)
                | Q(surprise__icontains=query)
                | Q(perspective_shift__icontains=query)
                | Q(illusion_released__icontains=query)
                | Q(remember_later__icontains=query)
                | Q(gratitude__icontains=query)
                | Q(observation_response__icontains=query)
            )
            .select_related()
            .order_by("-created_at")
        )

        for log in logs:
            # Find which journey this belongs to
            journey_stage = log.journey_stages.first()
            journey = journey_stage.journey if journey_stage else None
            results.append(
                {
                    "type": "healing_log",
                    "journey": journey,
                    "log": log,
                    "stage": log.get_stage_display(),
                    "snippet": _get_snippet(log, query),
                }
            )

        # Search InsightCheck
        insights = (
            InsightCheck.objects.filter(user=request.user)
            .filter(
                Q(key_understanding__icontains=query)
                | Q(meaningful_understanding__icontains=query)
                | Q(personal_principle__icontains=query)
            )
            .order_by("-created_at")
        )

        for insight in insights:
            results.append(
                {
                    "type": "insight_check",
                    "journey": None,
                    "log": insight,
                    "stage": "Insight Check",
                    "snippet": _get_snippet_insight(insight, query),
                }
            )

        # Search GrowthEntry
        growth = (
            GrowthEntry.objects.filter(user=request.user)
            .filter(
                Q(what_i_noticed__icontains=query)
                | Q(what_i_understand__icontains=query)
                | Q(my_next_step__icontains=query)
            )
            .order_by("-created_at")
        )

        for g in growth:
            results.append(
                {
                    "type": "growth_entry",
                    "journey": None,
                    "log": g,
                    "stage": "Growth Summary",
                    "snippet": _get_snippet_growth(g, query),
                }
            )

    context = {
        "query": query,
        "results": results,
        "total_results": len(results),
        "stages": STAGE_CHOICES,
    }
    return render(request, "core_healing_path/reflection_vault_search.html", context)


@login_required
def reflection_vault_analytics(request):
    """Analytics across all completed healing sessions."""
    user = request.user

    journey_ids = TransformationJourney.objects.filter(
        user=user,
        status__in=["completed", "paused"],
    ).values_list("id", flat=True)

    # Get all logs for completed journeys
    all_logs = HealingLog.objects.filter(journey_stages__journey_id__in=journey_ids)

    # Most common triggers
    triggers = Counter()
    for log in all_logs.filter(stage="tension_observer"):
        if log.trigger:
            triggers[
                log.get_trigger_display()
                if hasattr(log, "get_trigger_display")
                else log.trigger
            ] += 1

    # Most common tensions (from entry text)
    tension_keywords = _extract_keywords(all_logs.filter(stage="tension_observer"))

    # Most common limiting beliefs
    beliefs = Counter()
    for log in all_logs.filter(stage="belief_anchor"):
        if log.limiting_belief:
            beliefs[
                log.get_limiting_belief_display()
                if hasattr(log, "get_limiting_belief_display")
                else log.limiting_belief
            ] += 1

    # Most common clarity themes
    clarity_keywords = _extract_keywords(
        all_logs.filter(stage="clarity_flow"),
        fields=["clarity_statement", "understanding", "remember_later"],
    )

    # Growth trends - sessions over time
    from django.db.models.functions import TruncMonth

    monthly_sessions = (
        TransformationJourney.objects.filter(
            user=user, status__in=["completed", "paused"]
        )
        .annotate(month=TruncMonth("started_at"))
        .values("month")
        .annotate(count=Count("id"))
        .order_by("month")
    )

    # Average stages completed
    avg_stages = (
        TransformationJourney.objects.filter(user=user, status="completed").aggregate(
            avg_stages=Avg("stages__count")
        )["avg_stages"]
        or 0
    )

    # Transformation types distribution
    trans_types = (
        Transformation.objects.filter(user=user, status="finished")
        .values("transformation_type")
        .annotate(count=Count("id"))
        .order_by("-count")
    )

    # Most repeated thought patterns
    thought_patterns = Counter()
    for log in all_logs.filter(stage="thought_analyzer"):
        if log.thought_pattern_type:
            thought_patterns[
                log.get_thought_pattern_type_display()
                if hasattr(log, "get_thought_pattern_type_display")
                else log.thought_pattern_type
            ] += 1

    context = {
        "total_sessions": TransformationJourney.objects.filter(
            user=user, status__in=["completed", "paused"]
        ).count(),
        "total_completed": TransformationJourney.objects.filter(
            user=user, status="completed"
        ).count(),
        "avg_stages": round(avg_stages, 1),
        "top_triggers": triggers.most_common(10),
        "top_tensions": tension_keywords.most_common(10),
        "top_beliefs": beliefs.most_common(10),
        "top_clarity": clarity_keywords.most_common(10),
        "top_thought_patterns": thought_patterns.most_common(10),
        "monthly_sessions": list(monthly_sessions),
        "trans_types": list(trans_types),
        "stages": STAGE_CHOICES,
    }
    return render(request, "core_healing_path/reflection_vault_analytics.html", context)


def _get_snippet(log, query, max_len=200):
    """Extract a snippet around the query match."""
    text = " ".join(
        filter(
            None,
            [
                log.entry,
                log.trigger,
                log.limiting_belief,
                log.reframe,
                log.custom_affirmation,
                log.clarity_statement,
                log.understanding,
                log.surprise,
                log.perspective_shift,
                log.illusion_released,
                log.remember_later,
                log.gratitude,
                log.observation_response,
            ],
        )
    )
    query_lower = query.lower()
    idx = text.lower().find(query_lower)
    if idx == -1:
        return text[:max_len] + ("..." if len(text) > max_len else "")
    start = max(0, idx - 50)
    end = min(len(text), idx + max_len - 50)
    snippet = text[start:end]
    if start > 0:
        snippet = "..." + snippet
    if end < len(text):
        snippet = snippet + "..."
    return snippet


def _get_snippet_insight(insight, query, max_len=200):
    text = " ".join(
        filter(
            None,
            [
                insight.key_understanding,
                insight.meaningful_understanding,
                insight.personal_principle,
            ],
        )
    )
    query_lower = query.lower()
    idx = text.lower().find(query_lower)
    if idx == -1:
        return text[:max_len] + ("..." if len(text) > max_len else "")
    start = max(0, idx - 50)
    end = min(len(text), idx + max_len - 50)
    snippet = text[start:end]
    if start > 0:
        snippet = "..." + snippet
    if end < len(text):
        snippet = snippet + "..."
    return snippet


def _get_snippet_growth(growth, query, max_len=200):
    text = " ".join(
        filter(
            None,
            [
                growth.what_i_noticed,
                growth.what_i_understand,
                growth.my_next_step,
            ],
        )
    )
    query_lower = query.lower()
    idx = text.lower().find(query_lower)
    if idx == -1:
        return text[:max_len] + ("..." if len(text) > max_len else "")
    start = max(0, idx - 50)
    end = min(len(text), idx + max_len - 50)
    snippet = text[start:end]
    if start > 0:
        snippet = "..." + snippet
    if end < len(text):
        snippet = snippet + "..."
    return snippet


def _extract_keywords(queryset, fields=None, top_n=20):
    """Extract common keywords from text fields."""
    if fields is None:
        fields = ["entry"]

    stopwords = {
        "the",
        "a",
        "an",
        "and",
        "or",
        "but",
        "in",
        "on",
        "at",
        "to",
        "for",
        "of",
        "with",
        "by",
        "from",
        "up",
        "about",
        "into",
        "through",
        "during",
        "before",
        "after",
        "above",
        "below",
        "between",
        "under",
        "again",
        "further",
        "then",
        "once",
        "here",
        "there",
        "when",
        "where",
        "why",
        "how",
        "all",
        "each",
        "few",
        "more",
        "most",
        "other",
        "some",
        "such",
        "no",
        "nor",
        "not",
        "only",
        "own",
        "same",
        "so",
        "than",
        "too",
        "very",
        "can",
        "will",
        "just",
        "don",
        "should",
        "now",
        "i",
        "me",
        "my",
        "myself",
        "we",
        "our",
        "ours",
        "ourselves",
        "you",
        "your",
        "yours",
        "yourself",
        "yourselves",
        "he",
        "him",
        "his",
        "himself",
        "she",
        "her",
        "hers",
        "herself",
        "it",
        "its",
        "itself",
        "they",
        "them",
        "their",
        "theirs",
        "themselves",
        "what",
        "which",
        "who",
        "whom",
        "this",
        "that",
        "these",
        "those",
        "am",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "have",
        "has",
        "had",
        "having",
        "do",
        "does",
        "did",
        "doing",
        "would",
        "could",
        "should",
        "may",
        "might",
        "must",
        "ought",
        "need",
        "dare",
        "used",
        "use",
        "using",
        "feel",
        "feeling",
        "felt",
        "think",
        "thought",
        "thinking",
        "know",
        "known",
        "knowing",
        "notice",
        "noticed",
        "noticing",
        "see",
        "saw",
        "seen",
        "seeing",
        "find",
        "found",
        "finding",
        "get",
        "got",
        "getting",
        "go",
        "went",
        "gone",
        "going",
        "make",
        "made",
        "making",
        "take",
        "took",
        "taken",
        "taking",
        "come",
        "came",
        "coming",
        "want",
        "wanted",
        "wanting",
        "like",
        "liked",
        "liking",
        "need",
        "needed",
        "needing",
        "seem",
        "seemed",
        "seeming",
        "become",
        "became",
        "becoming",
        "it's",
        "i'm",
        "you're",
        "we're",
        "they're",
        "that's",
        "what's",
        "who's",
        "how's",
        "where's",
        "when's",
        "why's",
        "there's",
        "here's",
        "isn't",
        "aren't",
        "wasn't",
        "weren't",
        "haven't",
        "hasn't",
        "hadn't",
        "don't",
        "doesn't",
        "didn't",
        "won't",
        "wouldn't",
        "shouldn't",
        "can't",
        "couldn't",
        "mustn't",
        "needn't",
    }

    keywords = Counter()
    for log in queryset:
        for field in fields:
            text = getattr(log, field, "") or ""
            # Simple word extraction
            words = re.findall(r"\b[a-z]{3,}\b", text.lower())
            for word in words:
                if word not in stopwords and len(word) > 3:
                    keywords[word] += 1
    return keywords
