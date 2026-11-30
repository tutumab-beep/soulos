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

    def __str__(self):
        return f"SoulLog - {self.created_at.strftime('%Y-%m-%d %H:%M')}"
