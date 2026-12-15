from django.urls import path
from .views import (
    journal,
    add_entry,
    edit_entry,
    delete_entry,
    think_it_through,
    diary_list,
    diary_detail,
    diary_generate,
    diary_export,
    diary_sources,
)

app_name = "soullog"

urlpatterns = [
    path("", journal, name="journal"),
    path("add/", add_entry, name="add_entry"),
    path("think-it-through/", think_it_through, name="think_it_through"),
    path("edit/<int:entry_id>/", edit_entry, name="edit_entry"),
    path("delete/<int:entry_id>/", delete_entry, name="delete_entry"),
    path("diary/", diary_list, name="diary_list"),
    path("diary/generate/", diary_generate, name="diary_generate"),
    path("diary/<int:diary_id>/", diary_detail, name="diary_detail"),
    path("diary/<int:diary_id>/export/<str:fmt>/", diary_export, name="diary_export"),
    path("diary/<int:diary_id>/sources/", diary_sources, name="diary_sources"),
]
