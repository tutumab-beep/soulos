from django.urls import path
from .views import (
    journal,
    add_entry,
    edit_entry,
    delete_entry,
    think_it_through,
)

app_name = "soullog"

urlpatterns = [
    path("", journal, name="journal"),
    path("add/", add_entry, name="add_entry"),
    path("think-it-through/", think_it_through, name="think_it_through"),
    path("edit/<int:entry_id>/", edit_entry, name="edit_entry"),
    path("delete/<int:entry_id>/", delete_entry, name="delete_entry"),
]
