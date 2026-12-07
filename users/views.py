"""Представления приложения users (ПР14).

Регистрация построена на классах Django: RegisterView
наследует CreateView (стандартный цикл обработки формы
модели) и работает с CustomUserCreationForm, страница
успешной регистрации - RegisterView-компаньон на
TemplateView. Редактирование профиля - ProfileUpdateView
на UpdateView с LoginRequiredMixin: представление всегда
возвращает объект текущего пользователя (get_object()),
поэтому редактировать можно только собственные данные.
"""

from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import (
    CreateView,
    TemplateView,
    UpdateView,
)

from .forms import CustomUserCreationForm, UserProfileForm
from .models import User


class RegisterView(CreateView):
    """Регистрация нового пользователя (CreateView).

    GET-запрос показывает пустую форму, POST-запрос проверяет
    данные и создаёт объект модели. Пароль сохраняется в
    хешированном виде штатным механизмом UserCreationForm.
    После успешной регистрации пользователь перенаправляется
    на страницу подтверждения (users:register_done), а не
    сразу на вход: факт создания учётной записи показывается
    отдельно.
    """

    form_class = CustomUserCreationForm
    template_name = "registration/register.html"
    success_url = reverse_lazy("users:register_done")


class RegisterDoneView(TemplateView):
    """Страница успешной регистрации.

    TemplateView отображает статичный шаблон без объекта
    модели: учётная запись уже создана RegisterView, со
    страницы остаётся перейти к входу.
    """

    template_name = "registration/register_done.html"


class ProfileUpdateView(LoginRequiredMixin, UpdateView):
    """Просмотр и редактирование собственного профиля.

    LoginRequiredMixin ограничивает доступ: неавторизованный
    пользователь перенаправляется на страницу входа
    (настройка LOGIN_URL). get_object() возвращает
    request.user, поэтому страница не принимает идентификатор
    пользователя в URL: редактировать можно только собственный
    профиль, обращение к чужому по адресу невозможно.
    """

    model = User
    form_class = UserProfileForm
    template_name = "registration/profile.html"
    success_url = reverse_lazy("users:profile")

    def get_object(self, queryset=None):
        """Вернуть профиль текущего авторизованного пользователя."""
        return self.request.user
