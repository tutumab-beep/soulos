from django.contrib import admin

from .models import (
    Dream,
    DreamVersion,
    Insight,
    Interpretation,
    Reflection,
    ReflectionAnswer,
    ReflectionHistory,
)


@admin.register(Reflection)
class ReflectionAdmin(admin.ModelAdmin):
    list_display = ("created_at", "category", "status", "is_guided", "current_step")
    list_filter = ("category", "status", "is_guided")
    search_fields = ("prompt",)
    readonly_fields = ("created_at", "updated_at", "completed_at")


@admin.register(ReflectionAnswer)
class ReflectionAnswerAdmin(admin.ModelAdmin):
    list_display = ("reflection", "step", "skipped", "assumption", "updated_at")
    list_filter = ("step", "skipped", "assumption")
    readonly_fields = ("created_at", "updated_at")


@admin.register(ReflectionHistory)
class ReflectionHistoryAdmin(admin.ModelAdmin):
    list_display = ("reflection", "action", "created_at")
    list_filter = ("action",)
    search_fields = ("detail",)
    readonly_fields = ("created_at",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Dream)
class DreamAdmin(admin.ModelAdmin):
    list_display = ("title", "dream_date", "created_at", "updated_at")
    list_filter = ("dream_date",)
    search_fields = ("title", "narrative")
    readonly_fields = ("created_at", "updated_at")


@admin.register(DreamVersion)
class DreamVersionAdmin(admin.ModelAdmin):
    list_display = ("dream", "created_at")
    readonly_fields = ("created_at",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Interpretation)
class InterpretationAdmin(admin.ModelAdmin):
    list_display = ("dream", "interpretation_type", "is_current", "created_at")
    list_filter = ("interpretation_type", "is_current")
    readonly_fields = ("created_at", "updated_at")

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Insight)
class InsightAdmin(admin.ModelAdmin):
    list_display = ("user", "kind", "source_type", "created_at")
    list_filter = ("kind", "source_type")
    search_fields = ("content",)
    readonly_fields = ("created_at", "updated_at")
