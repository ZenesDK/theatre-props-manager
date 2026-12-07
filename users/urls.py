"""Маршруты приложения users (ПР14).

Страницы входа и выхода построены на встроенных
представлениях django.contrib.auth.views: LoginView
проверяет учётные данные и создаёт сессию, LogoutView
завершает её. Собственные классы представлений не нужны —
настраивается только шаблон и форма входа.
"""

from django.contrib.auth import views as auth_views
from django.urls import path

from .forms import LoginForm

app_name = "users"

urlpatterns = [
    # Страница входа пользователя: шаблон указывается явно,
    # форма - собственный класс на базе AuthenticationForm.
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="registration/login.html",
            form_class=LoginForm,
        ),
        name="login",
    ),
    # Выход пользователя: в Django 5.2 сеанс завершается
    # только POST-запросом (форма с CSRF-токеном в навигации).
    path(
        "logout/",
        auth_views.LogoutView.as_view(),
        name="logout",
    ),
]
