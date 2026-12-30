from django.db import OperationalError, ProgrammingError


def user_settings(request):
    user = getattr(request, "user", None)
    if user and user.is_authenticated:
        from system_apps.settings_app.models import UserSettings

        try:
            settings_obj, _ = UserSettings.objects.get_or_create(user=user)
            return {"user_settings": settings_obj}
        except (OperationalError, ProgrammingError):
            return {"user_settings": None}
    return {"user_settings": None}
