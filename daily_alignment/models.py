from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


ENERGY_LEVEL_CHOICES = [
    ("LOW", "Low"),
    ("MEDIUM", "Medium"),
    ("HIGH", "High"),
]

RITUAL_CATEGORY_CHOICES = [
    ("MORNING", "Morning"),
    ("DAY", "Day"),
    ("EVENING", "Evening"),
]

THOUGHT_TYPE_CHOICES = [
    ("THOUGHT", "Thought"),
    ("INSIGHT", "Insight"),
    ("QUESTION", "Question"),
    ("OBSERVATION", "Observation"),
    ("DISCOVERY", "Discovery"),
    ("REMINDER", "Reminder"),
    ("MEMORY", "Memory"),
    ("ASSUMPTION", "Assumption"),
    ("DECISION", "Decision"),
    ("VISION", "Vision"),
]


class DailyPlan(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="daily_plans")
    date = models.DateField(default=timezone.now)
    intention = models.TextField(blank=True)
    energy_level = models.CharField(
        max_length=10, choices=ENERGY_LEVEL_CHOICES, default="MEDIUM"
    )
    mantra = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date", "-id"]
        unique_together = ["user", "date"]

    def __str__(self):
        return f"{self.user.username} - {self.date}"


class DayPlanItem(models.Model):
    daily_plan = models.ForeignKey(
        DailyPlan, on_delete=models.CASCADE, related_name="items"
    )
    section = models.CharField(max_length=64, blank=True, default="General")
    title = models.CharField(max_length=200)
    time_hint = models.CharField(max_length=32, blank=True, default="")
    completed = models.BooleanField(default=False)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "id"]

    def __str__(self):
        label = (self.section or "General").strip()
        return f"[{label}] {self.title}"


class Priority(models.Model):
    daily_plan = models.ForeignKey(
        DailyPlan, on_delete=models.CASCADE, related_name="priorities"
    )
    title = models.CharField(max_length=200)
    completed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return self.title


class DailyTask(models.Model):
    daily_plan = models.ForeignKey(
        DailyPlan, on_delete=models.CASCADE, related_name="tasks"
    )
    title = models.CharField(max_length=200)
    thought_type = models.CharField(
        max_length=12, choices=THOUGHT_TYPE_CHOICES, default="THOUGHT"
    )
    completed = models.BooleanField(default=False)
    archived = models.BooleanField(default=False)
    tags = models.CharField(max_length=200, blank=True, default="")
    source = models.CharField(max_length=64, blank=True, default="")
    source_module = models.CharField(max_length=64, blank=True, default="")
    source_record = models.CharField(max_length=64, blank=True, default="")
    original_activity = models.CharField(max_length=200, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return self.title


class Ritual(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="rituals")
    title = models.CharField(max_length=200)
    category = models.CharField(max_length=10, choices=RITUAL_CATEGORY_CHOICES)

    class Meta:
        ordering = ["category", "title"]

    def __str__(self):
        return f"{self.get_category_display()}: {self.title}"


class RitualCompletion(models.Model):
    ritual = models.ForeignKey(
        Ritual, on_delete=models.CASCADE, related_name="completions"
    )
    date = models.DateField(default=timezone.now)
    completed = models.BooleanField(default=False)

    class Meta:
        ordering = ["-date"]
        unique_together = ["ritual", "date"]

    def __str__(self):
        return f"{self.ritual} - {self.date}"


class DailyReflection(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reflections")
    date = models.DateField(default=timezone.now)
    wins = models.TextField(blank=True)
    lessons = models.TextField(blank=True)
    gratitude = models.TextField(blank=True)

    class Meta:
        ordering = ["-date"]
        unique_together = ["user", "date"]

    def __str__(self):
        return f"{self.user.username} - {self.date}"


class DesiredFuture(models.Model):
    """The future the user is choosing — used for alignment scoring/timeline."""

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="desired_futures"
    )
    direction = models.CharField(max_length=200, blank=True, default="")
    why_it_matters = models.TextField(blank=True, default="")
    future_statement = models.CharField(max_length=255, blank=True, default="")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_active", "-updated_at"]

    def __str__(self):
        return f"{self.user.username} - {self.direction or self.future_statement}"