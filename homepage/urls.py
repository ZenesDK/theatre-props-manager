"""Маршруты приложения homepage."""

from django.urls import path

from . import views

app_name = "homepage"

urlpatterns = [
    # Главная страница: классовое представление TemplateView (ПР13).
    path("", views.IndexView.as_view(), name="index"),
]
