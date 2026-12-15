from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
from django.db.models import Avg, Count
from datetime import timedelta
import json

from .models import (
    FutureDirection,
    AlignmentEntry,
    Milestone,
    Anticipation,
    RealityCheck,
    AnticipationInsight,
    DailyPlan,
)


@login_required
def dashboard(request):
    """Main dashboard showing current direction"""
    active_direction = FutureDirection.objects.filter(
        user=request.user, is_active=True
    ).first()

    # Get recent alignment entries for stats
    recent_alignments = AlignmentEntry.objects.filter(
        future_direction__user=request.user
    ).order_by("-entry_date")[:7]

    # Calculate alignment streak
    streak = 0
    current_date = timezone.now().date()
    for alignment in recent_alignments:
        if alignment.entry_date == current_date - timedelta(days=streak):
            streak += 1
        else:
            break

    # Calculate average alignment score
    avg_score = (
        recent_alignments.aggregate(Avg("alignment_rating"))["alignment_rating__avg"]
        or 0
    )

    # Anticipation stats for dashboard cards
    active_anticipations = Anticipation.objects.filter(
        user=request.user, status="waiting"
    ).count()
    completed_anticipations = Anticipation.objects.filter(
        user=request.user, status__in=["completed", "reviewed"]
    ).count()

    total_reviewed = RealityCheck.objects.filter(
        anticipation__user=request.user
    ).count()
    correct_predictions = RealityCheck.objects.filter(
        anticipation__user=request.user, outcome="yes"
    ).count()
    prediction_accuracy = round(
        (correct_predictions / total_reviewed * 100) if total_reviewed > 0 else 0
    )

    # Upcoming check-ins for dashboard card
    upcoming_anticipations = Anticipation.objects.filter(
        user=request.user, status="waiting"
    ).order_by("reminder_date")[:3]
    upcoming_checkins = []
    for ant in upcoming_anticipations:
        delta = ant.reminder_date - timezone.now()
        days_remaining = max(delta.days, 0)
        upcoming_checkins.append(
            {
                "title": ant.title,
                "time": ant.reminder_date.strftime("%H:%M"),
                "days_remaining": days_remaining,
            }
        )

    context = {
        "active_direction": active_direction,
        "recent_alignments": recent_alignments,
        "alignment_streak": streak,
        "avg_alignment_score": round(avg_score, 1),
        "active_anticipations": active_anticipations,
        "completed_anticipations": completed_anticipations,
        "prediction_accuracy": prediction_accuracy,
        "upcoming_checkins": upcoming_checkins,
    }

    return render(request, "soul_anticipate/dashboard.html", context)


@login_required
def create_direction_start(request):
    """Start the direction creation wizard"""
    # Clear any existing wizard data
    if "wizard_data" in request.session:
        del request.session["wizard_data"]
    return redirect("soul_anticipate:create_direction_current_reality")


@login_required
def create_direction_current_reality(request):
    """Step 1: Current Reality"""
    if request.method == "POST":
        # Store step 1 data
        wizard_data = request.session.get("wizard_data", {})
        wizard_data.update(
            {
                "title": request.POST.get("title", ""),
                "short_description": request.POST.get("short_description", ""),
                "current_reality": request.POST.get("current_reality", ""),
            }
        )
        request.session["wizard_data"] = wizard_data
        return redirect("soul_anticipate:create_direction_chosen_future")

    # Pre-fill with existing data if available
    wizard_data = request.session.get("wizard_data", {})
    context = {
        "step": 1,
        "step_title": "Current Reality",
        "step_description": "What is true right now?",
        "form_data": wizard_data,
        "prev_url": None,
        "next_url": "soul_anticipate:create_direction_chosen_future",
    }
    return render(request, "soul_anticipate/wizard_step.html", context)


@login_required
def create_direction_chosen_future(request):
    """Step 2: Chosen Future"""
    if request.method == "POST":
        # Store step 2 data
        wizard_data = request.session.get("wizard_data", {})
        wizard_data.update(
            {
                "chosen_future": request.POST.get("chosen_future", ""),
            }
        )
        request.session["wizard_data"] = wizard_data
        return redirect("soul_anticipate:create_direction_why_it_matters")

    # Pre-fill with existing data if available
    wizard_data = request.session.get("wizard_data", {})
    context = {
        "step": 2,
        "step_title": "Chosen Future",
        "step_description": "What future are you intentionally moving toward?",
        "form_data": wizard_data,
        "prev_url": "soul_anticipate:create_direction_current_reality",
        "next_url": "soul_anticipate:create_direction_why_it_matters",
    }
    return render(request, "soul_anticipate/wizard_step.html", context)


@login_required
def create_direction_why_it_matters(request):
    """Step 3: Why It Matters"""
    if request.method == "POST":
        # Store step 3 data
        wizard_data = request.session.get("wizard_data", {})
        wizard_data.update(
            {
                "why_important": request.POST.get("why_important", ""),
            }
        )
        request.session["wizard_data"] = wizard_data
        return redirect("soul_anticipate:create_direction_target_date")

    # Pre-fill with existing data if available
    wizard_data = request.session.get("wizard_data", {})
    context = {
        "step": 3,
        "step_title": "Why It Matters",
        "step_description": "Why is this important to you?",
        "form_data": wizard_data,
        "prev_url": "soul_anticipate:create_direction_chosen_future",
        "next_url": "soul_anticipate:create_direction_target_date",
    }
    return render(request, "soul_anticipate/wizard_step.html", context)


@login_required
def create_direction_target_date(request):
    """Step 4: Target Date"""
    if request.method == "POST":
        # Store step 4 data
        wizard_data = request.session.get("wizard_data", {})
        wizard_data.update(
            {
                "target_date": request.POST.get("target_date", ""),
            }
        )
        request.session["wizard_data"] = wizard_data
        return redirect("soul_anticipate:create_direction_declaration")

    # Pre-fill with existing data if available
    wizard_data = request.session.get("wizard_data", {})
    context = {
        "step": 4,
        "step_title": "Target Date",
        "step_description": "When do you aim to achieve this future?",
        "form_data": wizard_data,
        "prev_url": "soul_anticipate:create_direction_why_it_matters",
        "next_url": "soul_anticipate:create_direction_declaration",
    }
    return render(request, "soul_anticipate/wizard_step.html", context)


@login_required
def create_direction_declaration(request):
    """Step 5: Declaration and Create"""
    if request.method == "POST":
        # Get all stored data
        wizard_data = request.session.get("wizard_data", {})

        # Validate that we have all required data
        required_fields = [
            "title",
            "short_description",
            "current_reality",
            "chosen_future",
            "why_important",
            "target_date",
        ]
        if all(wizard_data.get(field) for field in required_fields):
            # Deactivate any existing active direction
            FutureDirection.objects.filter(user=request.user, is_active=True).update(
                is_active=False
            )

            # Create new direction
            FutureDirection.objects.create(
                user=request.user,
                title=wizard_data["title"],
                short_description=wizard_data["short_description"],
                current_reality=wizard_data["current_reality"],
                chosen_future=wizard_data["chosen_future"],
                why_important=wizard_data["why_important"],
                target_date=wizard_data["target_date"],
                is_active=True,
            )

            # Clear wizard data from session
            if "wizard_data" in request.session:
                del request.session["wizard_data"]

            messages.success(request, "Your future direction has been created!")
            return redirect("soul_anticipate:dashboard")
        else:
            messages.error(request, "Please fill in all fields.")

    # Pre-fill with existing data if available
    wizard_data = request.session.get("wizard_data", {})
    # Generate the declaration preview
    declaration = ""
    if wizard_data.get("chosen_future"):
        declaration = f"I am intentionally moving toward:\n{wizard_data['chosen_future']}\n\nMy focus is aligned with this direction.\nI will move forward through consistent action and reflection."

    context = {
        "step": 5,
        "step_title": "Declaration",
        "step_description": "Review your intention and make it official.",
        "form_data": wizard_data,
        "declaration": declaration,
        "prev_url": "soul_anticipate:create_direction_target_date",
        "next_url": None,
        "is_declaration_step": True,
    }
    return render(request, "soul_anticipate/wizard_step.html", context)


@login_required
def direction_detail(request, direction_id):
    """View details of a specific future direction"""
    direction = get_object_or_404(FutureDirection, id=direction_id, user=request.user)

    # Get recent alignments
    recent_alignments = AlignmentEntry.objects.filter(
        future_direction=direction
    ).order_by("-entry_date")[:10]

    # Get milestones
    milestones = Milestone.objects.filter(future_direction=direction).order_by(
        "-created_at"
    )

    context = {
        "direction": direction,
        "recent_alignments": recent_alignments,
        "milestones": milestones,
    }

    return render(request, "soul_anticipate/direction_detail.html", context)


@login_required
def edit_direction(request, direction_id):
    """Edit an existing future direction"""
    direction = get_object_or_404(FutureDirection, id=direction_id, user=request.user)

    if request.method == "POST":
        title = request.POST.get("title")
        short_description = request.POST.get("short_description")
        current_reality = request.POST.get("current_reality")
        chosen_future = request.POST.get("chosen_future")
        why_important = request.POST.get("why_important")
        target_date = request.POST.get("target_date")
        is_active = request.POST.get("is_active") == "on"

        if (
            title
            and short_description
            and current_reality
            and chosen_future
            and why_important
            and target_date
        ):
            # If activating this direction, deactivate others
            if is_active:
                FutureDirection.objects.filter(
                    user=request.user, is_active=True
                ).exclude(id=direction_id).update(is_active=False)

            direction.title = title
            direction.short_description = short_description
            direction.current_reality = current_reality
            direction.chosen_future = chosen_future
            direction.why_important = why_important
            direction.target_date = target_date
            direction.is_active = is_active
            direction.save()

            messages.success(request, "Your future direction has been updated!")
            return redirect(
                "soul_anticipate:direction_detail", direction_id=direction.id
            )
        else:
            messages.error(request, "Please fill in all fields.")

    context = {
        "direction": direction,
    }

    return render(request, "soul_anticipate/edit_direction.html", context)


@login_required
def archive_direction(request, direction_id):
    """Archive a future direction"""
    direction = get_object_or_404(FutureDirection, id=direction_id, user=request.user)

    if request.method == "POST":
        direction.is_active = False
        direction.save()
        messages.success(request, "Your future direction has been archived.")
        return redirect("soul_anticipate:dashboard")

    return render(
        request, "soul_anticipate/archive_direction.html", {"direction": direction}
    )


@login_required
def daily_alignment(request):
    """Daily alignment reflection page"""
    active_direction = FutureDirection.objects.filter(
        user=request.user, is_active=True
    ).first()

    if not active_direction:
        messages.warning(
            request, "Please create a future direction before doing daily alignment."
        )
        return redirect("soul_anticipate:create_direction")

    # Check if alignment already exists for today
    today = timezone.now().date()
    existing_alignment = AlignmentEntry.objects.filter(
        future_direction=active_direction, entry_date=today
    ).first()

    # Alignment trend + history (single source of truth: AlignmentEntry)
    history = list(
        AlignmentEntry.objects.filter(future_direction=active_direction)
        .order_by("-entry_date")
        .values("entry_date", "alignment_rating")[:14]
    )
    ratings = [h["alignment_rating"] for h in history if h["alignment_rating"]]
    avg_alignment = round(sum(ratings) / len(ratings), 1) if ratings else None
    highest = max(history, key=lambda h: h["alignment_rating"]) if history else None
    lowest = min(history, key=lambda h: h["alignment_rating"]) if history else None
    # Simple trend: compare avg of last 3 vs previous 3
    recent_avg = (
        round(sum(ratings[:3]) / len(ratings[:3]), 1) if len(ratings) >= 1 else None
    )
    prev_avg = (
        round(sum(ratings[3:6]) / len(ratings[3:6]), 1) if len(ratings) >= 4 else None
    )
    trend = "steady"
    if recent_avg is not None and prev_avg is not None:
        if recent_avg > prev_avg:
            trend = "rising"
        elif recent_avg < prev_avg:
            trend = "falling"

    context = {
        "active_direction": active_direction,
        "existing_alignment": existing_alignment,
        "rating_range": list(range(1, 11)),  # ascending 1..10, horizontal
        "alignment_history": history,
        "avg_alignment": avg_alignment,
        "highest_alignment": highest,
        "lowest_alignment": lowest,
        "alignment_trend": trend,
    }

    return render(request, "soul_anticipate/daily_alignment.html", context)


@login_required
def save_daily_alignment(request):
    """Save daily alignment entry"""
    if request.method == "POST":
        active_direction = FutureDirection.objects.filter(
            user=request.user, is_active=True
        ).first()

        if not active_direction:
            return JsonResponse({"success": False, "error": "No active direction"})

        today = timezone.now().date()

        # Get or create alignment entry for today
        alignment, created = AlignmentEntry.objects.get_or_create(
            future_direction=active_direction,
            entry_date=today,
            defaults={
                "alignment_rating": request.POST.get("alignment_rating"),
                "question_1": request.POST.get("question_1"),
                "question_2": request.POST.get("question_2"),
                "question_3": request.POST.get("question_3"),
                "question_4": request.POST.get("question_4"),
                "supporting_future": request.POST.get("supporting_future", ""),
            },
        )

        if not created:
            # Update existing entry
            alignment.alignment_rating = request.POST.get("alignment_rating")
            alignment.question_1 = request.POST.get("question_1")
            alignment.question_2 = request.POST.get("question_2")
            alignment.question_3 = request.POST.get("question_3")
            alignment.question_4 = request.POST.get("question_4")
            alignment.supporting_future = request.POST.get("supporting_future", alignment.supporting_future)
            alignment.save()

        return JsonResponse({"success": True})

    return JsonResponse({"success": False, "error": "Invalid request"})


@login_required
def milestones(request):
    """View all milestones for user's active direction"""
    active_direction = FutureDirection.objects.filter(
        user=request.user, is_active=True
    ).first()

    if not active_direction:
        messages.warning(
            request, "Please create a future direction to view milestones."
        )
        return redirect("soul_anticipate:create_direction")

    milestones = Milestone.objects.filter(future_direction=active_direction).order_by(
        "-created_at"
    )

    completed_count = milestones.filter(completed=True).count()
    total_count = milestones.count()

    context = {
        "active_direction": active_direction,
        "milestones": milestones,
        "completed_count": completed_count,
        "remaining_count": total_count - completed_count,
    }

    return render(request, "soul_anticipate/milestones.html", context)


@login_required
def create_milestone(request):
    """Create a new milestone"""
    active_direction = FutureDirection.objects.filter(
        user=request.user, is_active=True
    ).first()

    if not active_direction:
        messages.warning(
            request, "Please create a future direction before creating milestones."
        )
        return redirect("soul_anticipate:create_direction")

    if request.method == "POST":
        title = request.POST.get("title")
        description = request.POST.get("description", "")

        if title:
            Milestone.objects.create(
                future_direction=active_direction, title=title, description=description
            )
            messages.success(request, "Milestone created successfully!")
            return redirect("soul_anticipate:milestones")
        else:
            messages.error(request, "Please provide a title for the milestone.")

    return render(
        request,
        "soul_anticipate/create_milestone.html",
        {"active_direction": active_direction},
    )


@login_required
def toggle_milestone(request, milestone_id):
    """Toggle milestone completion status"""
    if request.method == "POST":
        milestone = get_object_or_404(
            Milestone, id=milestone_id, future_direction__user=request.user
        )
        milestone.completed = not milestone.completed
        if milestone.completed:
            milestone.completed_date = timezone.now().date()
        else:
            milestone.completed_date = None
        milestone.save()

        return JsonResponse({"success": True, "completed": milestone.completed})

    return JsonResponse({"success": False})


@login_required
def anticipation_create(request):
    """Create a new anticipation - predict yourself"""
    OBSTACLE_CHOICES = [
        ("laziness", "Laziness"),
        ("fear", "Fear"),
        ("anxiety", "Anxiety"),
        ("urgency", "Urgency"),
        ("overthinking", "Overthinking"),
        ("excitement", "Excitement"),
        ("perfectionism", "Perfectionism"),
        ("self_doubt", "Self Doubt"),
        ("procrastination", "Procrastination"),
        ("fatigue", "Fatigue"),
        ("distraction", "Distraction"),
        ("unknown", "Unknown"),
        ("custom", "Custom"),
    ]

    EMOTION_CHOICES = [
        ("fear", "Fear"),
        ("excitement", "Excitement"),
        ("anxiety", "Anxiety"),
        ("frustration", "Frustration"),
        ("boredom", "Boredom"),
        ("doubt", "Doubt"),
        ("resistance", "Resistance"),
        ("uncertainty", "Uncertainty"),
        ("other", "Other"),
    ]

    REMINDER_CHOICES = [
        ("5_minutes", "5 minutes"),
        ("15_minutes", "15 minutes"),
        ("30_minutes", "30 minutes"),
        ("1_hour", "1 hour"),
        ("3_hours", "3 hours"),
        ("6_hours", "6 hours"),
        ("12_hours", "12 hours"),
        ("tomorrow", "Tomorrow"),
        ("2_days", "2 Days"),
        ("3_days", "3 Days"),
        ("1_week", "1 Week"),
        ("custom", "Custom DateTime"),
    ]

    if request.method == "POST":
        reminder_schedule = request.POST.get("reminder_schedule", "tomorrow")
        reminder_date = timezone.now()

        if reminder_schedule == "5_minutes":
            reminder_date = timezone.now() + timezone.timedelta(minutes=5)
        elif reminder_schedule == "15_minutes":
            reminder_date = timezone.now() + timezone.timedelta(minutes=15)
        elif reminder_schedule == "30_minutes":
            reminder_date = timezone.now() + timezone.timedelta(minutes=30)
        elif reminder_schedule == "1_hour":
            reminder_date = timezone.now() + timezone.timedelta(hours=1)
        elif reminder_schedule == "3_hours":
            reminder_date = timezone.now() + timezone.timedelta(hours=3)
        elif reminder_schedule == "6_hours":
            reminder_date = timezone.now() + timezone.timedelta(hours=6)
        elif reminder_schedule == "12_hours":
            reminder_date = timezone.now() + timezone.timedelta(hours=12)
        elif reminder_schedule == "tomorrow":
            reminder_date = (timezone.now() + timezone.timedelta(days=1)).replace(
                hour=9, minute=0, second=0, microsecond=0
            )
        elif reminder_schedule == "2_days":
            reminder_date = timezone.now() + timezone.timedelta(days=2)
        elif reminder_schedule == "3_days":
            reminder_date = timezone.now() + timezone.timedelta(days=3)
        elif reminder_schedule == "1_week":
            reminder_date = timezone.now() + timezone.timedelta(weeks=1)
        elif reminder_schedule == "custom":
            custom_date = request.POST.get("custom_datetime")
            if custom_date:
                from datetime import datetime

                reminder_date = datetime.fromisoformat(custom_date)

        Anticipation.objects.create(
            user=request.user,
            title=request.POST.get("title", ""),
            planned_action=request.POST.get("planned_action", ""),
            predicted_obstacle=request.POST.get("predicted_obstacle", ""),
            predicted_thought=request.POST.get("predicted_thought", ""),
            predicted_emotion=request.POST.get("predicted_emotion", ""),
            planned_response=request.POST.get("planned_response", ""),
            reminder_date=reminder_date,
            status="waiting",
        )
        messages.success(request, "Anticipation saved successfully.")
        return redirect("soul_anticipate:anticipation_active")

    context = {
        "obstacle_choices": OBSTACLE_CHOICES,
        "emotion_choices": EMOTION_CHOICES,
        "reminder_choices": REMINDER_CHOICES,
    }
    return render(request, "soul_anticipate/create_anticipation.html", context)


@login_required
def anticipation_active(request):
    """Display all active (waiting) anticipations"""
    anticipations = Anticipation.objects.filter(
        user=request.user, status="waiting"
    ).order_by("reminder_date")
    context = {"anticipations": anticipations}
    return render(request, "soul_anticipate/active_anticipations.html", context)


@login_required
def reality_check(request, anticipation_id):
    """Review a due anticipation - reality check"""
    anticipation = get_object_or_404(
        Anticipation, id=anticipation_id, user=request.user
    )

    if request.method == "POST":
        RealityCheck.objects.create(
            anticipation=anticipation,
            outcome=request.POST.get("outcome", ""),
            actual_result=request.POST.get("actual_result", ""),
            surprise=request.POST.get("surprise", ""),
            learning=request.POST.get("learning", ""),
        )
        anticipation.status = "reviewed"
        anticipation.save()
        messages.success(request, "Reality check saved.")
        return redirect("soul_anticipate:anticipation_active")

    context = {"anticipation": anticipation}
    return render(request, "soul_anticipate/reality_check.html", context)


@login_required
def anticipation_history(request):
    """Show timeline of reviewed anticipations"""
    reality_checks = (
        RealityCheck.objects.filter(anticipation__user=request.user)
        .select_related("anticipation")
        .order_by("-reviewed_at")
    )
    context = {"reality_checks": reality_checks}
    return render(request, "soul_anticipate/anticipation_history.html", context)


@login_required
def anticipation_insights(request):
    """Generate statistics and pattern discovery"""
    total = Anticipation.objects.filter(user=request.user).count()
    reviewed = RealityCheck.objects.filter(anticipation__user=request.user).count()
    correct = RealityCheck.objects.filter(
        anticipation__user=request.user, outcome="yes"
    ).count()
    accuracy = round((correct / reviewed * 100) if reviewed > 0 else 0, 1)

    # Most common obstacle
    obstacle_counts = (
        Anticipation.objects.filter(user=request.user)
        .values("predicted_obstacle")
        .annotate(count=Count("predicted_obstacle"))
        .order_by("-count")
    )

    # Most common thought
    thought_counts = (
        Anticipation.objects.filter(user=request.user)
        .values("predicted_thought")
        .annotate(count=Count("predicted_thought"))
        .order_by("-count")
    )

    # Most common emotion
    emotion_counts = (
        Anticipation.objects.filter(user=request.user)
        .values("predicted_emotion")
        .annotate(count=Count("predicted_emotion"))
        .order_by("-count")
    )

    context = {
        "total_predictions": total,
        "prediction_accuracy": accuracy,
        "obstacle_counts": obstacle_counts,
        "thought_counts": thought_counts,
        "emotion_counts": emotion_counts,
    }
    return render(request, "soul_anticipate/anticipation_insights.html", context)


@login_required
def plan_tomorrow(request):
    """Plan Tomorrow - create or view tomorrow's plan"""
    tomorrow = timezone.now().date() + timezone.timedelta(days=1)
    plan = DailyPlan.objects.filter(user=request.user, target_date=tomorrow).first()

    if request.method == "POST":
        if plan:
            messages.info(request, "A plan for tomorrow already exists.")
            return redirect("soul_anticipate:plan_tomorrow")

        intention = request.POST.get("intention", "").strip()
        priority_1 = request.POST.get("priority_1", "").strip()
        priority_2 = request.POST.get("priority_2", "").strip()
        priority_3 = request.POST.get("priority_3", "").strip()
        toughest_challenge = request.POST.get("toughest_challenge", "").strip()
        drift_risks = list(request.POST.getlist("drift_risks"))
        custom_drift = request.POST.get("custom_drift_risk", "").strip()

        errors = []
        if not intention:
            errors.append("Intention is required.")
        elif len(intention) > 200:
            errors.append("Intention must be 200 characters or less.")
        if not priority_1 or not priority_2 or not priority_3:
            errors.append("All 3 priorities are required.")
        if not toughest_challenge:
            errors.append("The toughest challenge is required.")

        if custom_drift and custom_drift not in drift_risks:
            drift_risks.append(custom_drift)

        if errors:
            for error in errors:
                messages.error(request, error)
        else:
            DailyPlan.objects.create(
                user=request.user,
                target_date=tomorrow,
                intention=intention,
                priority_1=priority_1,
                priority_2=priority_2,
                priority_3=priority_3,
                toughest_challenge=toughest_challenge,
                drift_risks=drift_risks,
            )
            messages.success(request, "Tomorrow's plan created.")
            return redirect("soul_anticipate:plan_tomorrow")

    context = {
        "plan": plan,
        "tomorrow": tomorrow,
        "drift_risk_options": [
            "Overthinking",
            "Distractions",
            "Avoidance",
            "Social Media",
            "Gaming",
            "Gambling",
            "Fatigue",
            "Stress",
            "Unplanned Tasks",
            "Other",
        ],
    }
    return render(request, "soul_anticipate/plan_tomorrow.html", context)


@login_required
def save_reflection(request):
    """Save end of day reflection for a daily plan"""
    if request.method == "POST":
        target_date = request.POST.get("target_date")
        plan = get_object_or_404(DailyPlan, user=request.user, target_date=target_date)

        plan.completed = request.POST.get("completed", "").strip()
        plan.lessons = request.POST.get("lessons", "").strip()
        plan.drift_notes = request.POST.get("drift_notes", "").strip()
        plan.returned = request.POST.get("returned", "")
        plan.save()

        messages.success(request, "Your reflection has been saved.")
        return redirect("soul_anticipate:plan_tomorrow")

    return redirect("soul_anticipate:plan_tomorrow")
