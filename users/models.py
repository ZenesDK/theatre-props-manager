"""Модель пользователя проекта (ПР14).

Пользовательская модель User наследуется от AbstractUser:
стандартные поля и механизмы аутентификации Django
(username, password, email, is_active, is_staff,
is_superuser, last_login, date_joined) достаются по
наследованию, дополнительно сохраняется поле name,
использовавшееся в предыдущих практических работах
для отображения имени в интерфейсе.

Модель подключается настройкой AUTH_USER_MODEL в
theaterprops/settings.py; обращения к ней из кода
выполняются функцией get_user_model(), а в связях
других моделей - строкой settings.AUTH_USER_MODEL.
"""

from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Пользователь TheaterProps на базе AbstractUser.

    Пароль не хранится в открытом виде: AbstractUser
    обеспечивает хеширование при set_password() и проверку
    хеша при аутентификации. Поле email наследуется от
    AbstractUser и используется для восстановления пароля.
    """

    # Дополнительное поле с именем пользователя, которое
    # отображается в интерфейсе (навигация, профиль).
    name = models.CharField(
        "Имя",
        max_length=150,
    )

    # Поля, запрашиваемые командой createsuperuser
    # помимо обязательного username.
    REQUIRED_FIELDS = ["email", "name"]

    class Meta:
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"

    def __str__(self) -> str:
        """Вернуть имя пользователя для отображения."""
        return self.name or self.username
