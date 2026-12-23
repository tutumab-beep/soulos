import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class ReflectionQuerySet(models.QuerySet):
    def for_user(self, user):
        if user is None or not user.is_authenticated:
            return self.none()
        return self.filter(user=user)


class Reflection(models.Model):
    """A single everyday-reflection session (quick or guided)."""

    CATEGORY_CHOICES = [
        ("situation", "Understand a situation"),
        ("assumption", "Examine an assumption"),
        ("belief", "Explore a belief"),
        ("emotion", "Understand an emotional reaction"),
        ("decision", "Reflect on a decision"),
        ("uncategorized", "Just writing freely"),
    ]

    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("in_progress", "In progress"),
        ("completed", "Completed"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="soul_reflections",
    )
    category = models.CharField(
        max_length=20, choices=CATEGORY_CHOICES, default="uncategorized"
    )
    is_guided = models.BooleanField(default=False)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")
    current_step = models.PositiveSmallIntegerField(default=0)
    prompt = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    objects = ReflectionQuerySet.as_manager()

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"Reflection {self.id} ({self.status})"

    @property
    def is_complete(self):
        return self.status == "completed" and self.completed_at is not None

    def mark_complete(self, when=None):
        self.status = "completed"
        self.completed_at = when or timezone.now()
        self.save(update_fields=["status", "completed_at", "updated_at"])


class ReflectionAnswer(models.Model):
    """One guided-prompt answer per reflection per step (skips are preserved)."""

    GUIDED_PROMPTS = [
        "What happened?",
        "What do you think it means?",
        "What might you be assuming?",
        "What evidence supports your interpretation?",
        "What evidence challenges it?",
        "What other explanations are possible?",
        "What have you learned?",
        "What would you like to do next?",
    ]

    reflection = models.ForeignKey(
        Reflection,
        on_delete=models.CASCADE,
        related_name="answers",
    )
    step = models.PositiveSmallIntegerField(default=1)
    prompt_key = models.CharField(max_length=40, blank=True, default="")
    answer = models.TextField(blank=True, default="")
    assumption = models.BooleanField(default=False)
    evidence = models.TextField(blank=True, default="")
    skipped = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["step"]
        constraints = [
            models.UniqueConstraint(
                fields=["reflection", "step"],
                name="soulrefl_unique_answer_per_step",
            )
        ]

    def __str__(self):
        return f"Answer step {self.step} for {self.reflection_id}"


class ReflectionHistory(models.Model):
    """Append-only audit log for reflections (never edited or deleted)."""

    ACTION_CHOICES = [
        ("created", "Created"),
        ("step_saved", "Step saved"),
        ("completed", "Completed"),
        ("updated", "Updated"),
        ("deleted", "Deleted"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reflection = models.ForeignKey(
        Reflection,
        on_delete=models.CASCADE,
        related_name="history",
    )
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    detail = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if kwargs.get("force_insert"):
            kwargs.pop("force_insert")
            super().save(*args, **kwargs)
            return
        if self.pk is not None:
            raise ValueError("ReflectionHistory records are append-only.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("ReflectionHistory records are append-only.")


class DreamQuerySet(models.QuerySet):
    def for_user(self, user):
        if user is None or not user.is_authenticated:
            return self.none()
        return self.filter(user=user)


class Dream(models.Model):
    """A dream record. Its narrative is immutable; edits append DreamVersion rows."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="dreams",
    )
    title = models.CharField(max_length=200)
    narrative = models.TextField()
    dream_date = models.DateField(default=timezone.now)
    feelings_on_waking = models.TextField(blank=True, default="")
    waking_experience = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = DreamQuerySet.as_manager()

    class Meta:
        ordering = ["-dream_date", "-created_at"]

    def __str__(self):
        return f"{self.title} ({self.dream_date})"

    def current_narrative(self):
        version = self.versions.order_by("-created_at").first()
        return version.narrative if version else self.narrative

    def edit_narrative(self, new_narrative, when=None):
        """Append a version; the original narrative is never modified."""
        self.versions.create(narrative=new_narrative, created_at=when or timezone.now())
        self.updated_at = when or timezone.now()
        self.save(update_fields=["updated_at"])


class DreamVersion(models.Model):
    """Immutable snapshot of a dream narrative, oldest first."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    dream = models.ForeignKey(
        Dream,
        on_delete=models.CASCADE,
        related_name="versions",
    )
    narrative = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Version of dream {self.dream_id}"


class Interpretation(models.Model):
    """Append-only dream interpretation. Content is never edited; new perspectives are new rows."""

    TYPE_CHOICES = [
        ("association", "Personal association"),
        ("meaning", "Possible meaning"),
        ("insight", "Insight"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    dream = models.ForeignKey(
        Dream,
        on_delete=models.CASCADE,
        related_name="interpretations",
    )
    content = models.TextField()
    interpretation_type = models.CharField(
        max_length=20, choices=TYPE_CHOICES, default="association"
    )
    is_current = models.BooleanField(default=True)
    superseded_by = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="supersedes",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Interpretation of dream {self.dream_id}"

    def supersede(self, new_interpretation):
        """Mark this interpretation as replaced, preserving it for history."""
        self.is_current = False
        self.superseded_by = new_interpretation
        self.save(update_fields=["is_current", "superseded_by", "updated_at"])


class InsightQuerySet(models.QuerySet):
    def for_user(self, user):
        if user is None or not user.is_authenticated:
            return self.none()
        return self.filter(user=user)


class Insight(models.Model):
    """Personal insight, observation, assumption, or open question."""

    KIND_CHOICES = [
        ("observation", "Observation"),
        ("assumption", "Assumption"),
        ("open_question", "Open question"),
        ("discovery", "Discovery"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="soul_reflection_insights",
    )
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default="observation")
    content = models.TextField()
    source_type = models.CharField(
        max_length=20,
        choices=[("reflection", "Reflection"), ("dream", "Dream")],
        default="reflection",
    )
    source_id = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = InsightQuerySet.as_manager()

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_kind_display()} insight"
