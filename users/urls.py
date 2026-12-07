"""Маршруты приложения users (ПР14).

Страницы входа, выхода, смены и восстановления пароля
построены на встроенных представлениях
django.contrib.auth.views: собственные классы не нужны —
настраивается шаблон, форма и адрес перенаправления после
успешной операции (success_url через reverse_lazy, чтобы
URL вычислялся после загрузки всех маршрутов).
"""

from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views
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
    # Смена пароля авторизованным пользователем: требуется
    # текущий пароль (PasswordChangeForm проверяет его).
    path(
        "password-change/",
        auth_views.PasswordChangeView.as_view(
            template_name="registration/password_change_form.html",
            success_url=reverse_lazy("users:password_change_done"),
        ),
        name="password_change",
    ),
    # Подтверждение успешной смены пароля.
    path(
        "password-change/done/",
        auth_views.PasswordChangeDoneView.as_view(
            template_name="registration/password_change_done.html",
        ),
        name="password_change_done",
    ),
    # Запрос на восстановление пароля: письмо формируется
    # из шаблонов password_reset_email.html и
    # password_reset_subject.txt и сохраняется почтовым
    # бэкендом в каталоге sent_emails.
    path(
        "password-reset/",
        auth_views.PasswordResetView.as_view(
            template_name="registration/password_reset_form.html",
            email_template_name=(
                "registration/password_reset_email.html"
            ),
            subject_template_name=(
                "registration/password_reset_subject.txt"
            ),
            success_url=reverse_lazy("users:password_reset_done"),
        ),
        name="password_reset",
    ),
    # Подтверждение отправки письма. Django намеренно не
    # сообщает, существует ли учётная запись с таким адресом.
    path(
        "password-reset/done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="registration/password_reset_done.html",
        ),
        name="password_reset_done",
    ),
    # Форма установки нового пароля по ссылке из письма:
    # uidb64 - закодированный идентификатор пользователя,
    # token - токен подтверждения операции.
    path(
        "password-reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="registration/password_reset_confirm.html",
            success_url=reverse_lazy("users:password_reset_complete"),
        ),
        name="password_reset_confirm",
    ),
    # Подтверждение успешного восстановления пароля.
    path(
        "password-reset/complete/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="registration/password_reset_complete.html",
        ),
        name="password_reset_complete",
    ),
    # Регистрация нового пользователя: CreateView с формой
    # на базе UserCreationForm (пароль хешируется штатно).
    path(
        "register/",
        views.RegisterView.as_view(),
        name="register",
    ),
    # Страница успешной регистрации: TemplateView с ссылкой
    # на вход. Адрес перенаправления RegisterView указывает
    # на неё (users:register_done).
    path(
        "register-done/",
        views.RegisterDoneView.as_view(),
        name="register_done",
    ),
    # Просмотр и редактирование профиля текущего пользователя.
    # Доступ ограничен LoginRequiredMixin, объект - request.user:
    # идентификатор в URL не передаётся.
    path(
        "profile/",
        views.ProfileUpdateView.as_view(),
        name="profile",
    ),
]
