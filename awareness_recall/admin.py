from django.contrib import admin

from .models import AwarenessRecall


@admin.register(AwarenessRecall)
class AwarenessRecallAdmin(admin.ModelAdmin):
    list_display = ("user", "interruption_type", "requires_attention", "created_at")
    search_fields = ("user__username", "original_intention", "next_action")
