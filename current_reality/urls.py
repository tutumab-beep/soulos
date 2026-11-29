from django.urls import path
from . import views

app_name = "current_reality"

urlpatterns = [
    path("", views.index, name="index"),
    path("next-insight/", views.next_insight, name="next_insight"),
]
