"""Контекстный процессор приложения users (ПР14).

Передаёт во все шаблоны признак «менеджер бронирований»:
переменная доступна в base.html и наследующих шаблонах
без изменения каждого представления. Регистрируется
в settings.py в списке context_processors рядом с
процессорами auth и props.
"""


def navigation_context(request):
    """Вернуть переменные навигации для всех шаблонов.

    Признак is_manager основан на разрешении
    reservations.change_reservation, назначенном через
    группу «Менеджеры бронирований» или индивидуально.
    Для неавторизованного пользователя (AnonymousUser)
    проверка has_perm() всегда возвращает False, но она
    защищена условием is_authenticated: у анонима метода
    has_perm нет прав вообще, вычисление не выполняется.
    """
    return {
        "is_manager": (
            request.user.is_authenticated
            and request.user.has_perm(
                "reservations.change_reservation",
            )
        ),
    }
