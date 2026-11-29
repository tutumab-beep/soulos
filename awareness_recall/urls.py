from django.urls import path
from . import views

app_name = "awareness_recall"

urlpatterns = [
    path("start/", views.start, name="start"),
    path("", views.index, name="index"),
]
