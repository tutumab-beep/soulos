from django.urls import path
from . import views

app_name = "daily_alignment"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("rituals/", views.rituals, name="rituals"),
    path("reflection/", views.reflection, name="reflection"),
    path("add-priority/", views.add_priority, name="add_priority"),
    path(
        "toggle-priority/<int:priority_id>/",
        views.toggle_priority,
        name="toggle_priority",
    ),
    path(
        "delete-priority/<int:priority_id>/",
        views.delete_priority,
        name="delete_priority",
    ),
    path("edit-priority/<int:priority_id>/", views.edit_priority, name="edit_priority"),
    path("add-task/", views.add_task, name="add_task"),
    path("toggle-task/<int:task_id>/", views.toggle_task, name="toggle_task"),
    path("delete-task/<int:task_id>/", views.delete_task, name="delete_task"),
    path("edit-task/<int:task_id>/", views.edit_task, name="edit_task"),
    path("archive-task/<int:task_id>/", views.archive_task, name="archive_task"),
    path("quick-capture/", views.quick_capture, name="quick_capture"),
    path("save-mantra/", views.save_mantra, name="save_mantra"),
    path("save-desired-future/", views.save_desired_future, name="save_desired_future"),
    path("random-inspiration/", views.random_inspiration, name="random_inspiration"),
    path("unactioned/", views.unactioned, name="unactioned"),
    path(
        "restore-thought/<int:task_id>/", views.restore_thought, name="restore_thought"
    ),
    path("day-plan/", views.day_plan, name="day_plan"),
    path("day-plan/items/add/", views.add_day_plan_item, name="add_day_plan_item"),
    path(
        "day-plan/items/<int:item_id>/toggle/",
        views.toggle_day_plan_item,
        name="toggle_day_plan_item",
    ),
    path(
        "day-plan/items/<int:item_id>/delete/",
        views.delete_day_plan_item,
        name="delete_day_plan_item",
    ),
    path(
        "day-plan/import-big-3/",
        views.import_big_3_to_day_plan,
        name="import_big_3_to_day_plan",
    ),
    path(
        "day-plan/rollover/",
        views.rollover_day_plan_items,
        name="rollover_day_plan_items",
    ),
    path("save-reflection/", views.save_reflection, name="save_reflection"),
]