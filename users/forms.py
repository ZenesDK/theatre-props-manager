"""Формы приложения users (ПР14).

Форма входа унаследована от стандартной AuthenticationForm:
проверку учётных данных, обработку неактивных учётных записей
и создание пользовательской сессии выполняет Django,
собственный класс добавляет русские подписи полей и понятное
сообщение об ошибке входа.

Форма регистрации CustomUserCreationForm унаследована от
UserCreationForm: пароль и его подтверждение (password1,
password2) предоставляются базовым классом вместе с
штатными валидаторами Django, сохранение пароля в
хешированном виде выполняет set_password() базовой формы.

Форма профиля UserProfileForm - ModelForm на модели
пользователя: редактируются только имя для отображения
и электронная почта, логин в форму не входит.
"""

from django import forms
from django.contrib.auth.forms import (
    AuthenticationForm,
    UserCreationForm,
)

from .models import User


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


class CustomUserCreationForm(UserCreationForm):
    """Форма регистрации нового пользователя.

    Базовый класс UserCreationForm проверяет пароль
    валидаторами Django (длина, похожесть на имя и почту,
    распространённые пароли, одни цифры) и совпадение
    значений password1/password2, а также уникальность
    логина. Дополнительно: email обязательный - адрес
    понадобится для восстановления пароля; логин ограничен
    150 символами, как в модели.
    """

    # Переопределение поля: русская подпись и явное
    # ограничение длины, соответствующее модели User.
    username = forms.CharField(
        label="Логин",
        max_length=150,
    )

    name = forms.CharField(
        label="Имя для отображения",
        max_length=150,
    )

    email = forms.EmailField(
        required=True,
        label="Электронная почта",
    )

    class Meta:
        model = User
        fields = ("username", "name", "email")

    # Порядок отображения полей формы: данные учётной записи,
    # затем пароль и его подтверждение из базового класса.
    field_order = [
        "username",
        "name",
        "email",
        "password1",
        "password2",
    ]


class UserProfileForm(forms.ModelForm):
    """Форма редактирования профиля пользователя.

    ModelForm на модели users.User. Логин (username)
    намеренно не входит в список полей: он используется
    для входа и не может быть изменён через страницу
    профиля. Имя и электронная почта редактируются.
    """

    class Meta:
        model = User
        fields = ("name", "email")
        labels = {
            "name": "Имя для отображения",
            "email": "Электронная почта",
        }
        widgets = {
            "name": forms.TextInput(
                attrs={"class": "form-control"},
            ),
            "email": forms.EmailInput(
                attrs={"class": "form-control"},
            ),
        }
