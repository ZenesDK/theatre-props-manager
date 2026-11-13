"""Контекстный процессор приложения props (ПР10).

Передаёт общие данные проекта во все шаблоны: значения
доступны в base.html и наследующих шаблонах без изменения
каждого представления. Регистрируется в settings.py
в списке context_processors.
"""

from .models import Prop


def props_context(request):
    """Вернуть общие данные TheaterProps для шаблонов.

    request — текущий HTTP-запрос; возвращаемый словарь
    становится частью контекста каждого шаблона.
    """
    # Актуальное число предметов из базы данных.
    return {
        "site_name": "TheaterProps",
        "props_count": Prop.objects.count(),
    }
