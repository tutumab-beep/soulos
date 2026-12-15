from django.urls import path
from . import views

app_name = "core_healing_path"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("start-healing-flow/", views.start_healing_flow, name="start_healing_flow"),
    path(
        "stage/tension-observer/",
        views.stage_view,
        {"stage_key": "tension_observer"},
        name="tension_observer",
    ),
    path(
        "stage/awareness-lens/",
        views.stage_view,
        {"stage_key": "awareness_lens"},
        name="awareness_lens",
    ),
    path(
        "stage/belief-anchor/",
        views.stage_view,
        {"stage_key": "belief_anchor"},
        name="belief_anchor",
    ),
    path(
        "stage/thought-analyzer/",
        views.stage_view,
        {"stage_key": "thought_analyzer"},
        name="thought_analyzer",
    ),
    path(
        "stage/alignment-practice/",
        views.stage_view,
        {"stage_key": "alignment_practice"},
        name="alignment_practice",
    ),
    path(
        "stage/clarity-flow/",
        views.stage_view,
        {"stage_key": "clarity_flow"},
        name="clarity_flow",
    ),
    path(
        "stage/insight-check/",
        views.insight_check,
        name="insight_check",
    ),
    path("toggle-reminder/", views.toggle_reminder, name="toggle_reminder"),
    path("journeys/", views.journeys, name="journeys"),
    path("journey/<int:journey_id>/", views.journey_detail, name="journey_detail"),
    path("log-trigger/", views.log_trigger, name="log_trigger"),
    path(
        "log-tension/", views.log_tension_and_redirect, name="log_tension_and_redirect"
    ),
    path(
        "save-awareness/",
        views.save_awareness_and_redirect,
        name="save_awareness_and_redirect",
    ),
    path("log-tension/", views.log_tension, name="log_tension"),
    path("log-awareness/", views.log_awareness, name="log_awareness"),
    path("log-belief-anchor/", views.log_belief_anchor, name="log_belief_anchor"),
    path("log-thought/", views.log_thought, name="log_thought"),
    path(
        "log-alignment-practice/",
        views.log_alignment_practice,
        name="log_alignment_practice",
    ),
    path("log-celebration/", views.log_celebration, name="log_celebration"),
    path(
        "transformation-log/",
        views.transformation_log,
        name="transformation_log",
    ),
    path("edit-tension/<int:entry_id>/", views.edit_tension, name="edit_tension"),
    path("edit-awareness/<int:entry_id>/", views.edit_awareness, name="edit_awareness"),
    path(
        "edit-belief-anchor/<int:entry_id>/",
        views.edit_belief_anchor,
        name="edit_belief_anchor",
    ),
    path("edit-thought/<int:entry_id>/", views.edit_thought, name="edit_thought"),
    path(
        "edit-alignment-practice/<int:entry_id>/",
        views.edit_alignment_practice,
        name="edit_alignment_practice",
    ),
    path(
        "edit-celebration/<int:entry_id>/",
        views.edit_celebration,
        name="edit_celebration",
    ),
    path(
        "transformation/<int:transformation_id>/",
        views.view_transformation,
        name="view_transformation",
    ),
    path(
        "transformation/<int:transformation_id>/edit/",
        views.edit_transformation,
        name="edit_transformation",
    ),
    # Reflection Vault / Healing Reflection Archive
    path("reflection-vault/", views.reflection_vault, name="reflection_vault"),
    path(
        "reflection-vault/journey/<int:journey_id>/",
        views.reflection_vault_detail,
        name="reflection_vault_detail",
    ),
    path(
        "reflection-vault/stage/<str:stage_key>/",
        views.reflection_vault_by_stage,
        name="reflection_vault_by_stage",
    ),
    path(
        "reflection-vault/insights/",
        views.reflection_vault_insights,
        name="reflection_vault_insights",
    ),
    path(
        "reflection-vault/beliefs/",
        views.reflection_vault_beliefs,
        name="reflection_vault_beliefs",
    ),
    path(
        "reflection-vault/clarity/",
        views.reflection_vault_clarity,
        name="reflection_vault_clarity",
    ),
    path(
        "reflection-vault/search/",
        views.reflection_vault_search,
        name="reflection_vault_search",
    ),
    path(
        "reflection-vault/analytics/",
        views.reflection_vault_analytics,
        name="reflection_vault_analytics",
    ),
    path("choose-stage/", views.choose_stage, name="choose_stage"),
    path("summary/", views.session_summary, name="session_summary"),
    path("summary/save-to-soullog/", views.save_to_soullog, name="save_to_soullog"),
]
