from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm
from django.http import HttpResponse
from django.utils import timezone
from datetime import datetime
import csv

from .models import UserSettings


@login_required
def settings_dashboard(request):
    settings_obj, created = UserSettings.objects.get_or_create(user=request.user)
    context = {
        "settings_obj": settings_obj,
        "reminder_time_choices": UserSettings.REMINDER_TIME_CHOICES,
    }
    return render(request, "system_apps/settings_app/settings_dashboard.html", context)


@login_required
def save_appearance(request):
    if request.method == "POST":
        settings_obj, _ = UserSettings.objects.get_or_create(user=request.user)
        settings_obj.theme = request.POST.get("theme", "dark")
        settings_obj.font_size = request.POST.get("font_size", "medium")
        settings_obj.save()
        messages.success(request, "Appearance settings saved successfully.")
        return redirect("settings_app:settings_dashboard")
    return redirect("settings_app:settings_dashboard")


@login_required
def save_notifications(request):
    if request.method == "POST":
        settings_obj, _ = UserSettings.objects.get_or_create(user=request.user)
        settings_obj.ritual_reminders = request.POST.get("ritual_reminders") == "on"
        settings_obj.task_reminders = request.POST.get("task_reminders") == "on"
        settings_obj.alignment_reminders = (
            request.POST.get("alignment_reminders") == "on"
        )
        settings_obj.reminder_time = request.POST.get("reminder_time", "08:00")
        settings_obj.save()
        messages.success(request, "Notification settings saved successfully.")
        return redirect("settings_app:settings_dashboard")
    return redirect("settings_app:settings_dashboard")


@login_required
def save_preferences(request):
    if request.method == "POST":
        settings_obj, _ = UserSettings.objects.get_or_create(user=request.user)
        settings_obj.dashboard_layout = request.POST.get("dashboard_layout", "standard")
        settings_obj.four_forces_enabled = (
            request.POST.get("four_forces_enabled") == "on"
        )
        settings_obj.save()
        messages.success(request, "SoulOS preferences saved successfully.")
        return redirect("settings_app:settings_dashboard")
    return redirect("settings_app:settings_dashboard")


@login_required
def change_password(request):
    if request.method == "POST":
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, "Your password was changed successfully.")
            return redirect("settings_app:settings_dashboard")
        else:
            for field, errors in form.errors.items():
                label = (
                    "Password"
                    if field in ("new_password1", "new_password2")
                    else "Old password"
                )
                for error in errors:
                    messages.error(request, f"{label}: {error}")
            return redirect("settings_app:settings_dashboard")
    return redirect("settings_app:settings_dashboard")


@login_required
def logout_view(request):
    from django.contrib.auth import logout

    logout(request)
    messages.success(request, "You have been logged out successfully.")
    return redirect("index")


@login_required
def backup_data(request):
    import json

    settings_obj, _ = UserSettings.objects.get_or_create(user=request.user)
    timestamp = timezone.now().strftime("%Y%m%d_%H%M%S")
    filename = f"soulos_backup_{request.user.username}_{timestamp}.json"

    data = {
        "exported_at": timezone.now().isoformat(),
        "user": request.user.username,
        "settings": {
            "theme": settings_obj.theme,
            "font_size": settings_obj.font_size,
            "ritual_reminders": settings_obj.ritual_reminders,
            "task_reminders": settings_obj.task_reminders,
            "alignment_reminders": settings_obj.alignment_reminders,
            "reminder_time": settings_obj.reminder_time,
            "dashboard_layout": settings_obj.dashboard_layout,
            "four_forces_enabled": settings_obj.four_forces_enabled,
        },
    }

    response = HttpResponse(json.dumps(data, indent=2), content_type="application/json")
    response["Content-Disposition"] = f"attachment; filename={filename}"
    return response


@login_required
def export_journal(request):
    return generate_csv_export(request)


def _build_pdf(lines):
    """Build a minimal, dependency-free single-page PDF from text lines."""

    def esc(s):
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    content_lines = ["BT", "/F1 12 Tf", "50 740 Td"]
    for i, line in enumerate(lines):
        if i == 0:
            content_lines.append(f"({esc(line)}) Tj")
        else:
            content_lines.append(f"0 -16 Td ({esc(line)}) Tj")
    content_lines.append("ET")
    stream = "\n".join(content_lines).encode("latin-1", "replace")

    objects = [
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Resources<</Font<</F1 5 0 R>>>>/Contents 4 0 R>>",
        b"<</Length "
        + str(len(stream)).encode()
        + b">>stream\n"
        + stream
        + b"\nendstream",
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
    ]

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj".encode() + obj + b"endobj\n"

    xref_pos = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer<</Size {len(objects) + 1}/Root 1 0 R>>\nstartxref\n{xref_pos}\n%%EOF".encode()
    return bytes(out)


@login_required
def export_pdf(request):
    user = request.user
    lines = [
        "SoulOS Summary",
        f"User: {user.username}",
        f"Generated: {timezone.now().strftime('%Y-%m-%d %H:%M')}",
        "",
    ]

    # Best-effort counts across modules
    def _count(label, fn):
        try:
            lines.append(f"{label}: {fn()}")
        except Exception:
            lines.append(f"{label}: 0")

    _count(
        "Thoughts Captured",
        lambda: (
            __import__("daily_alignment.models", fromlist=["DailyTask"])
            .DailyTask.objects.filter(daily_plan__user=user)
            .count()
        ),
    )
    _count(
        "Healing Sessions",
        lambda: (
            __import__("Core_healing_path.models", fromlist=["HealingLog"])
            .HealingLog.objects.filter(user=user)
            .count()
        ),
    )
    _count(
        "Awareness Recalls",
        lambda: (
            __import__("awareness_recall.models", fromlist=["AwarenessRecall"])
            .AwarenessRecall.objects.filter(user=user)
            .count()
        ),
    )
    _count(
        "Active Anticipations",
        lambda: (
            __import__("soul_anticipate.models", fromlist=["Anticipation"])
            .Anticipation.objects.filter(user=user, status="waiting")
            .count()
        ),
    )

    response = HttpResponse(_build_pdf(lines), content_type="application/pdf")
    ts = timezone.now().strftime("%Y%m%d_%H%M%S")
    response["Content-Disposition"] = (
        f"attachment; filename=soulos_summary_{user.username}_{ts}.pdf"
    )
    return response


@login_required
def restore_backup(request):
    import json

    if request.method == "POST" and request.FILES.get("backup_file"):
        try:
            data = json.load(request.FILES["backup_file"])
            settings_obj, _ = UserSettings.objects.get_or_create(user=request.user)
            s = data.get("settings", {})
            if "theme" in s:
                settings_obj.theme = s["theme"]
            if "font_size" in s:
                settings_obj.font_size = s["font_size"]
            if "reminder_time" in s:
                settings_obj.reminder_time = s["reminder_time"]
            if "dashboard_layout" in s:
                settings_obj.dashboard_layout = s["dashboard_layout"]
            settings_obj.save()
            messages.success(request, "Backup restored successfully.")
        except Exception:
            messages.error(request, "Could not restore backup. Invalid file.")
        return redirect("settings_app:settings_dashboard")
    return redirect("settings_app:settings_dashboard")


@login_required
def delete_data(request):
    if request.method == "POST":
        user = request.user
        try:
            from daily_alignment.models import DailyPlan, Ritual

            DailyPlan.objects.filter(user=user).delete()
            Ritual.objects.filter(user=user).delete()
        except Exception:
            pass
        try:
            from Core_healing_path.models import HealingLog

            HealingLog.objects.filter(user=user).delete()
        except Exception:
            pass
        try:
            from awareness_recall.models import AwarenessRecall

            AwarenessRecall.objects.filter(user=user).delete()
        except Exception:
            pass
        try:
            from soul_anticipate.models import Anticipation

            Anticipation.objects.filter(user=user).delete()
        except Exception:
            pass
        try:
            from system_apps.profile_app.models import (
                DailyForceLog,
                RitualLog,
                ResilienceLog,
                FaithLog,
                EmpathyLog,
                Goal,
                ProgressLog,
            )

            for m in (
                DailyForceLog,
                RitualLog,
                ResilienceLog,
                FaithLog,
                EmpathyLog,
                Goal,
                ProgressLog,
            ):
                m.objects.filter(user=user).delete()
        except Exception:
            pass
        messages.success(
            request, "Your SoulOS data has been deleted. Your account remains."
        )
    return redirect("settings_app:settings_dashboard")


@login_required
def delete_account(request):
    if request.method == "POST":
        user = request.user
        from django.contrib.auth import logout

        logout(request)
        user.delete()
        messages.success(request, "Your account and all data have been deleted.")
        return redirect("index")
    return redirect("settings_app:settings_dashboard")


def generate_csv_export(request):
    user = request.user
    timestamp = timezone.now().strftime("%Y%m%d_%H%M%S")
    filename = f"soulos_export_{user.username}_{timestamp}.csv"

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f"attachment; filename={filename}"

    writer = csv.writer(response)
    writer.writerow(["SoulOS Data Export"])
    writer.writerow(["User", user.username])
    writer.writerow(["Export Date", timezone.now().strftime("%Y-%m-%d %H:%M:%S")])
    writer.writerow([])

    settings_obj = getattr(user, "settings", None)
    if settings_obj:
        writer.writerow(["Category", "Setting", "Value"])
        writer.writerow(["Appearance", "Theme", settings_obj.theme])
        writer.writerow(["Appearance", "Font Size", settings_obj.font_size])
        writer.writerow(
            ["Notifications", "Ritual Reminders", settings_obj.ritual_reminders]
        )
        writer.writerow(
            ["Notifications", "Task Reminders", settings_obj.task_reminders]
        )
        writer.writerow(
            ["Notifications", "Alignment Reminders", settings_obj.alignment_reminders]
        )
        writer.writerow(["Notifications", "Reminder Time", settings_obj.reminder_time])
        writer.writerow(
            ["Preferences", "Dashboard Layout", settings_obj.dashboard_layout]
        )
        writer.writerow(
            ["Preferences", "Four Forces Enabled", settings_obj.four_forces_enabled]
        )
        writer.writerow([])

    return response
