"""Формы приложения users (ПР14).

Форма входа унаследована от стандартной AuthenticationForm:
проверку учётных данных, обработку неактивных учётных записей
и создание пользовательской сессии выполняет Django,
собственный класс добавляет русские подписи полей и понятное
сообщение об ошибке входа.
"""

from django.contrib.auth.forms import AuthenticationForm


class LoginForm(AuthenticationForm):
    """Форма входа на основе AuthenticationForm.

    Стандартная механика аутентификации сохраняется:
    authenticate() проверяет логин и пароль, login()
    создаёт сессию. Переопределены только подписи полей
    и текст ошибки при некорректных учётных данных.
    """

    error_messages = {
        "invalid_login": (
            "Неверное имя пользователя или пароль."
        ),
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Имя пользователя"
        self.fields["password"].label = "Пароль"
        self.fields["username"].widget.attrs["class"] = (
            "form-control"
        )
        self.fields["password"].widget.attrs["class"] = (
            "form-control"
        )
