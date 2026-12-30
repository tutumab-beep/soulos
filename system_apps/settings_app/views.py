from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash, logout
from django.contrib.auth.forms import PasswordChangeForm
from django.http import HttpResponse
from django.utils import timezone
import csv
import json

from .models import UserSettings

_VALID_THEMES = {k for k, _ in UserSettings.THEME_CHOICES}
_VALID_FONTS = {k for k, _ in UserSettings.FONT_SIZE_CHOICES}
_VALID_LAYOUTS = {k for k, _ in UserSettings.DASHBOARD_LAYOUT_CHOICES}
_VALID_TIMES = {k for k, _ in UserSettings.REMINDER_TIME_CHOICES}
_VALID_REGIONS = {k for k, _ in UserSettings.REGION_CHOICES}
_VALID_TIMEZONES = {k for k, _ in UserSettings.TIMEZONE_CHOICES}


def _pick_choice(value, valid_set, fallback):
    return value if value in valid_set else fallback


def _pick_timezone(value, fallback):
    if not value:
        return fallback
    if value in _VALID_TIMEZONES:
        return value
    try:
        ZoneInfo(value)
        return value
    except ZoneInfoNotFoundError:
        return fallback


@login_required
def settings_dashboard(request):
    settings_obj, _ = UserSettings.objects.get_or_create(user=request.user)
    context = {
        "settings_obj": settings_obj,
        "theme_choices": UserSettings.THEME_CHOICES,
        "font_size_choices": UserSettings.FONT_SIZE_CHOICES,
        "dashboard_layout_choices": UserSettings.DASHBOARD_LAYOUT_CHOICES,
        "reminder_time_choices": UserSettings.REMINDER_TIME_CHOICES,
        "region_choices": UserSettings.REGION_CHOICES,
        "timezone_choices": UserSettings.TIMEZONE_CHOICES,
    }
    return render(request, "system_apps/settings_app/settings_dashboard.html", context)


@login_required
def save_preferences(request):
    if request.method != "POST":
        return redirect("settings_app:settings_dashboard")

    settings_obj, _ = UserSettings.objects.get_or_create(user=request.user)
    settings_obj.theme = _pick_choice(
        request.POST.get("theme"), _VALID_THEMES, settings_obj.theme
    )
    settings_obj.font_size = _pick_choice(
        request.POST.get("font_size"), _VALID_FONTS, settings_obj.font_size
    )
    settings_obj.region = _pick_choice(
        request.POST.get("region"), _VALID_REGIONS, settings_obj.region
    )
    settings_obj.timezone = _pick_timezone(
        request.POST.get("timezone"), settings_obj.timezone
    )
    settings_obj.dashboard_layout = _pick_choice(
        request.POST.get("dashboard_layout"),
        _VALID_LAYOUTS,
        settings_obj.dashboard_layout,
    )
    settings_obj.reminder_time = _pick_choice(
        request.POST.get("reminder_time"), _VALID_TIMES, settings_obj.reminder_time
    )

    if "ritual_reminders" in request.POST or request.POST.get("section") == "all":
        settings_obj.ritual_reminders = bool(request.POST.get("ritual_reminders"))
        settings_obj.task_reminders = bool(request.POST.get("task_reminders"))
        settings_obj.alignment_reminders = bool(request.POST.get("alignment_reminders"))
        settings_obj.four_forces_enabled = bool(request.POST.get("four_forces_enabled"))

    settings_obj.save()
    messages.success(request, "Settings saved.")
    return redirect("settings_app:settings_dashboard")


@login_required
def save_appearance(request):
    """Backwards-compatible alias for saving appearance + density."""
    return save_preferences(request)


@login_required
def change_password(request):
    if request.method == "POST":
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, "Your password was changed successfully.")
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


@login_required
def logout_view(request):
    logout(request)
    messages.success(request, "You have been logged out successfully.")
    return redirect("index")


@login_required
def backup_data(request):
    settings_obj, _ = UserSettings.objects.get_or_create(user=request.user)
    now = timezone.localtime(timezone.now())
    settings_obj.last_backup_at = now
    settings_obj.save(update_fields=["last_backup_at"])

    timestamp = now.strftime("%Y%m%d_%H%M%S")
    filename = f"soulos_backup_{request.user.username}_{timestamp}.json"

    data = {
        "exported_at": now.isoformat(),
        "user": request.user.username,
        "settings": {
            "theme": settings_obj.theme,
            "font_size": settings_obj.font_size,
            "region": settings_obj.region,
            "timezone": settings_obj.timezone,
            "dashboard_layout": settings_obj.dashboard_layout,
            "ritual_reminders": settings_obj.ritual_reminders,
            "task_reminders": settings_obj.task_reminders,
            "alignment_reminders": settings_obj.alignment_reminders,
            "reminder_time": settings_obj.reminder_time,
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
    out += (
        f"trailer<</Size {len(objects) + 1}/Root 1 0 R>>\nstartxref\n{xref_pos}\n%%EOF".encode()
    )
    return bytes(out)


@login_required
def export_pdf(request):
    user = request.user
    local_now = timezone.localtime(timezone.now())
    lines = [
        "SoulOS Summary",
        f"User: {user.username}",
        f"Generated: {local_now.strftime('%Y-%m-%d %H:%M')}",
        "",
    ]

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
    ts = local_now.strftime("%Y%m%d_%H%M%S")
    response["Content-Disposition"] = (
        f"attachment; filename=soulos_summary_{user.username}_{ts}.pdf"
    )
    return response


@login_required
def restore_backup(request):
    if request.method == "POST" and request.FILES.get("backup_file"):
        try:
            data = json.load(request.FILES["backup_file"])
            settings_obj, _ = UserSettings.objects.get_or_create(user=request.user)
            s = data.get("settings", {})
            settings_obj.theme = _pick_choice(s.get("theme"), _VALID_THEMES, settings_obj.theme)
            settings_obj.font_size = _pick_choice(
                s.get("font_size"), _VALID_FONTS, settings_obj.font_size
            )
            settings_obj.region = _pick_choice(
                s.get("region"), _VALID_REGIONS, settings_obj.region
            )
            settings_obj.timezone = _pick_timezone(
                s.get("timezone"), settings_obj.timezone
            )
            settings_obj.dashboard_layout = _pick_choice(
                s.get("dashboard_layout"), _VALID_LAYOUTS, settings_obj.dashboard_layout
            )
            settings_obj.reminder_time = _pick_choice(
                s.get("reminder_time"), _VALID_TIMES, settings_obj.reminder_time
            )
            for flag in (
                "ritual_reminders",
                "task_reminders",
                "alignment_reminders",
                "four_forces_enabled",
            ):
                if isinstance(s.get(flag), bool):
                    setattr(settings_obj, flag, s[flag])
            settings_obj.save()
            messages.success(request, "Backup restored successfully.")
        except Exception:
            messages.error(request, "Could not restore backup. Invalid JSON file.")
    return redirect("settings_app:settings_dashboard")


@login_required
def delete_data(request):
    if request.method == "POST":
        if request.POST.get("confirm_delete") != "DELETE":
            messages.error(request, "Type DELETE to confirm wiping your SoulOS data.")
            return redirect("settings_app:settings_dashboard")

        user = request.user
        for module_path, model_names, filter_kwargs in [
            ("daily_alignment.models", ["DailyPlan", "Ritual"], {"user": user}),
            ("Core_healing_path.models", ["HealingLog"], {"user": user}),
            ("awareness_recall.models", ["AwarenessRecall"], {"user": user}),
            ("soul_anticipate.models", ["Anticipation"], {"user": user}),
        ]:
            try:
                mod = __import__(module_path, fromlist=model_names)
                for name in model_names:
                    getattr(mod, name).objects.filter(**filter_kwargs).delete()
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
        if request.POST.get("confirm_account") != "DELETE":
            messages.error(request, "Type DELETE to confirm account deletion.")
            return redirect("settings_app:settings_dashboard")

        user = request.user
        logout(request)
        user.delete()
        messages.success(request, "Your account and all data have been deleted.")
        return redirect("index")
    return redirect("settings_app:settings_dashboard")


def generate_csv_export(request):
    user = request.user
    local_now = timezone.localtime(timezone.now())
    timestamp = local_now.strftime("%Y%m%d_%H%M%S")
    filename = f"soulos_export_{user.username}_{timestamp}.csv"

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f"attachment; filename={filename}"

    writer = csv.writer(response)
    writer.writerow(["SoulOS Data Export"])
    writer.writerow(["User", user.username])
    writer.writerow(["Export Date", local_now.strftime("%Y-%m-%d %H:%M:%S")])
    writer.writerow([])

    settings_obj = getattr(user, "settings", None)
    if settings_obj:
        writer.writerow(["Category", "Setting", "Value"])
        writer.writerow(["Appearance", "Theme", settings_obj.theme])
        writer.writerow(["Appearance", "Font Size", settings_obj.font_size])
        writer.writerow(["Region", "Country/Region", settings_obj.region])
        writer.writerow(["Region", "Time Zone", settings_obj.timezone])
        writer.writerow(["Experience", "Density", settings_obj.dashboard_layout])
        writer.writerow(["Reminders", "Time", settings_obj.reminder_time])
        writer.writerow([])

    return response