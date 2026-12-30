from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
import uuid


class FutureDirection(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="future_directions"
    )
    title = models.CharField(max_length=200)
    short_description = models.TextField(max_length=500)
    current_reality = models.TextField()
    chosen_future = models.TextField()
    why_important = models.TextField()
    target_date = models.DateField()
    is_active = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):
        # Ensure only one active direction per user
        if self.is_active:
            active_directions = FutureDirection.objects.filter(
                user=self.user, is_active=True
            ).exclude(pk=self.pk)

            if active_directions.exists():
                # Deactivate the current active direction
                active_directions.update(is_active=False)

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} - {self.user.username}"

    @property
    def days_remaining(self):
        if self.target_date:
            delta = self.target_date - timezone.now().date()
            return max(delta.days, 0)
        return None

    @property
    def is_overdue(self):
        if self.target_date:
            return timezone.now().date() > self.target_date
        return False

    class Meta:
        ordering = ["-is_active", "-created_at"]


class AlignmentEntry(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    future_direction = models.ForeignKey(
        FutureDirection, on_delete=models.CASCADE, related_name="alignment_entries"
    )
    entry_date = models.DateField(default=timezone.now)
    alignment_rating = models.IntegerField(
        choices=[(i, str(i)) for i in range(1, 11)],
        validators=[MinValueValidator(1), MaxValueValidator(10)],
    )
    question_1 = models.TextField()  # What action moved you toward your future today?
    question_2 = models.TextField()  # What challenged your direction today?
    question_3 = models.TextField()  # What did you learn today?
    question_4 = models.TextField()  # What is your next aligned action?
    supporting_future = models.TextField(
        blank=True, default=""
    )  # How does this support my chosen future?
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Alignment for {self.future_direction.title} on {self.entry_date}"

    class Meta:
        ordering = ["-entry_date"]
        unique_together = ["future_direction", "entry_date"]


class Milestone(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    future_direction = models.ForeignKey(
        FutureDirection, on_delete=models.CASCADE, related_name="milestones"
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    completed = models.BooleanField(default=False)
    completed_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} - {self.future_direction.title}"

    class Meta:
        ordering = ["-created_at"]


class UserProgress(models.Model):
    id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="progress_records"
    )
    module_name = models.CharField(max_length=100)
    current_page = models.CharField(blank=True, max_length=200)
    current_step = models.CharField(blank=True, max_length=200)
    current_substep = models.CharField(blank=True, max_length=200)
    current_tab = models.CharField(blank=True, max_length=100)
    entered_data = models.JSONField(blank=True, default=dict)
    timestamp = models.DateTimeField(default=timezone.now)
    completion_status = models.CharField(
        choices=[
            ("not_started", "Not Started"),
            ("in_progress", "In Progress"),
            ("completed", "Completed"),
            ("paused", "Paused"),
        ],
        default="in_progress",
        max_length=20,
    )
    is_active = models.BooleanField(default=True)

    def save_progress(self, **kwargs):
        """Update progress fields and save"""
        for key, value in kwargs.items():
            if hasattr(self, key):
                setattr(self, key, value)
        self.timestamp = timezone.now()
        self.save()

    def __str__(self):
        return f"{self.user.username} - {self.module_name} - {self.completion_status}"

    class Meta:
        ordering = ["-timestamp"]
        unique_together = [("user", "module_name")]


class Anticipation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="anticipate_daily_plans"
    )
    title = models.CharField(max_length=200)
    planned_action = models.TextField()
    predicted_obstacle = models.CharField(max_length=100)
    predicted_thought = models.CharField(max_length=500)
    predicted_emotion = models.CharField(max_length=100)
    planned_response = models.TextField(blank=True)
    reminder_date = models.DateTimeField()
    status = models.CharField(
        max_length=20,
        choices=[
            ("waiting", "Waiting"),
            ("completed", "Completed"),
            ("reviewed", "Reviewed"),
        ],
        default="waiting",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.title} - {self.user.username}"

    class Meta:
        ordering = ["-created_at"]


class RealityCheck(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    anticipation = models.ForeignKey(
        Anticipation, on_delete=models.CASCADE, related_name="reality_checks"
    )
    outcome = models.CharField(
        max_length=20,
        choices=[
            ("yes", "Yes"),
            ("no", "No"),
            ("partially", "Partially"),
        ],
    )
    actual_result = models.TextField(blank=True)
    surprise = models.TextField(blank=True)
    learning = models.TextField(blank=True)
    reviewed_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Reality Check: {self.anticipation.title}"

    class Meta:
        ordering = ["-reviewed_at"]


class AnticipationInsight(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="anticipation_insights"
    )
    pattern_type = models.CharField(max_length=100)
    pattern_value = models.CharField(max_length=200)
    occurrences = models.PositiveIntegerField(default=1)
    accuracy_score = models.FloatField(default=0.0)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.pattern_type}: {self.pattern_value}"

    class Meta:
        unique_together = [("user", "pattern_type", "pattern_value")]
        ordering = ["-accuracy_score", "-occurrences"]


class DailyPlan(models.Model):
    id = models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True)
    target_date = models.DateField()
    intention = models.CharField(max_length=200)
    priority_1 = models.CharField(max_length=200)
    priority_2 = models.CharField(max_length=200)
    priority_3 = models.CharField(max_length=200)
    toughest_challenge = models.CharField(max_length=200)
    drift_risks = models.JSONField(blank=True, default=list)
    completed = models.TextField(blank=True)
    lessons = models.TextField(blank=True)
    drift_notes = models.TextField(blank=True)
    returned = models.CharField(blank=True, max_length=20)
    created_at = models.DateTimeField(auto_now_add=True)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="anticipate_daily_plan_records",
    )

    class Meta:
        ordering = ["-target_date", "-created_at"]
        unique_together = [("user", "target_date")]

    def __str__(self):
        return f"{self.user.username} - {self.target_date}"
