from django.urls import path
from .views import home, life_timeline

app_name = "dashboard_app"

urlpatterns = [
    path("", home, name="home"),
    path("timeline/", life_timeline, name="life_timeline"),
]
