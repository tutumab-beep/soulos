from django.db import models
from django.contrib.auth.models import User


class SoulLog(models.Model):
    ENTRY_TYPE_CHOICES = [
        ("JOURNAL", "Journal"),
        ("THINK_IT_THROUGH", "Think It Through"),
        ("REFLECTION", "Reflection"),
        ("EXPRESSION", "Expression"),
        ("LIFE_EXPERIENCE", "Life Experience"),
        ("INSIGHT", "Insight"),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="soullog_entries",
        null=True,
        blank=True,
    )
    content = models.TextField()
    mood = models.CharField(max_length=50, blank=True)
    tags = models.CharField(max_length=200, blank=True)
    anchor = models.CharField(max_length=100, blank=True)
    entry_type = models.CharField(
        max_length=20, choices=ENTRY_TYPE_CHOICES, default="JOURNAL"
    )
    source_module = models.CharField(max_length=64, blank=True, default="")
    source_record = models.CharField(max_length=64, blank=True, default="")
    original_question = models.CharField(max_length=200, blank=True, default="")
    created_from_think_it_through = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    linked_to_ego_balance = models.BooleanField(default=False)
    linked_to_four_forces = models.BooleanField(default=False)
    past_influence = models.TextField(blank=True, default="")
    present_focus = models.TextField(blank=True, default="")
    future_direction = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "-created_at"]),
            models.Index(fields=["user", "entry_type", "-created_at"]),
        ]

    def __str__(self):
        return f"SoulLog - {self.created_at.strftime('%Y-%m-%d %H:%M')}"


class DailyDiary(models.Model):
    """One readable diary per user per day, generated from that day's entries.

    Source entries are snapshotted in ``source_entries`` so the diary remains
    readable even if an original entry is later edited or deleted.
    """

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="daily_diaries"
    )
    date = models.DateField()
    entry_count = models.PositiveIntegerField(default=0)
    summary = models.TextField(blank=True, default="")
    themes = models.JSONField(default=list, blank=True)
    key_insight = models.TextField(blank=True, default="")
    narrative = models.TextField(blank=True, default="")
    # [{"source": "soullog", "source_id": 1, "label": "...", "text": "...", "created_at": iso}]
    source_entries = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date"]
        unique_together = ["user", "date"]

    def __str__(self):
        return f"Daily Diary - {self.user.username} - {self.date}"
