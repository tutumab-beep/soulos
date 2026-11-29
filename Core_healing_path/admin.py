from django.contrib import admin

from .models import InsightCheck


@admin.register(InsightCheck)
class InsightCheckAdmin(admin.ModelAdmin):
    list_display = ("user", "created_at")
    search_fields = ("user__username", "key_understanding", "personal_principle")
