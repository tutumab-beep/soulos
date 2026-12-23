from django.urls import path

from . import views

app_name = "soul_reflection"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("new/", views.reflection_start, name="reflection_start"),
    path("history/", views.reflection_history, name="reflection_history"),
    path("search/", views.reflection_search, name="reflection_search"),
    path("<uuid:pk>/", views.reflection_detail, name="reflection_detail"),
    path("<uuid:pk>/edit/", views.reflection_edit, name="reflection_edit"),
    path("<uuid:pk>/delete/", views.reflection_delete, name="reflection_delete"),
    path("<uuid:pk>/step/<int:step>/", views.reflection_step, name="reflection_step"),
    path(
        "<uuid:pk>/answer/<int:step>/",
        views.reflection_answer_ajax,
        name="reflection_answer_ajax",
    ),
    path("dreams/", views.dream_list, name="dream_list"),
    path("dreams/new/", views.dream_create, name="dream_create"),
    path("dreams/<uuid:pk>/", views.dream_detail, name="dream_detail"),
    path("dreams/<uuid:pk>/edit/", views.dream_edit, name="dream_edit"),
    path("dreams/<uuid:pk>/delete/", views.dream_delete, name="dream_delete"),
    path(
        "dreams/<uuid:pk>/interpretations/new/",
        views.interpretation_create,
        name="interpretation_create",
    ),
    path(
        "dreams/<uuid:pk>/interpretations/<uuid:interpretation_pk>/revise/",
        views.interpretation_revise,
        name="interpretation_revise",
    ),
    path("insights/", views.insight_list, name="insight_list"),
    path("insights/new/", views.insight_create, name="insight_create"),
    path("integrations/", views.integrations_preview, name="integrations_preview"),
]
