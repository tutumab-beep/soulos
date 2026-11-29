from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class AwarenessRecall(models.Model):
    INTERRUPTION_CHOICES = [
        ("THOUGHT", "Thought"),
        ("EMOTION", "Emotion"),
        ("URGENCY", "Urgency"),
        ("DISTRACTION", "Distraction"),
        ("PLANNING", "Planning"),
        ("MEMORY", "Memory"),
        ("FEAR", "Fear"),
        ("DOUBT", "Doubt"),
        ("PHYSICAL", "Physical discomfort"),
        ("UNKNOWN", "Unknown"),
        ("OTHER", "Other"),
    ]

    ATTENTION_CHOICES = [
        ("YES", "Yes"),
        ("NO", "No"),
        ("NOT_SURE", "Not Sure"),
    ]

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="awareness_recalls"
    )
    previous_page = models.CharField(max_length=255, blank=True, default="")
    original_intention = models.TextField()
    interruption_type = models.CharField(
        max_length=16, choices=INTERRUPTION_CHOICES, default="UNKNOWN"
    )
    requires_attention = models.CharField(
        max_length=8, choices=ATTENTION_CHOICES, default="NOT_SURE"
    )
    interruption_notes = models.TextField(blank=True, default="")
    next_action = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Recall - {self.user.username} - {self.created_at:%Y-%m-%d %H:%M}"
