from django.urls import path
from .views import (
    dashboard,
    update_profile,
    ritual_create,
    goal_create,
    progress_create,
)

app_name = "profile_app"

urlpatterns = [
    path("", dashboard, name="dashboard"),
    path("update/", update_profile, name="update_profile"),
    path("ritual/add/", ritual_create, name="ritual_create"),
    path("goal/add/", goal_create, name="goal_create"),
    path("progress/add/", progress_create, name="progress_create"),
]