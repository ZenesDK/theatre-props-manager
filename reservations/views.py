"""Страницы бронирований: список с фильтрами и сортировкой,
карточка брони, статистика.

Начиная с ПР9 данные получают средствами Django ORM:
модели Reservation, Production, Employee (приложение
reservations) и Prop (приложение props). Фильтрация по
внешним ключам выполняется без ручного JOIN, связанные
объекты загружаются select_related(), статистика строится
агрегатными функциями Count и Q. Доменные классы ПР3 и
JSON-хранилище сохранены как предыдущая реализация
предметной области (консольный интерфейс).
"""

from datetime import datetime

from django.core.paginator import Paginator
from django.db.models import Count, F, Q
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render

from props.models import Prop
from reservations.models import Production, Reservation


def reservations(request: HttpRequest) -> HttpResponse:
    """Активные брони из ORM с фильтрацией и сортировкой.

    Активные брони выбираются методом active() пользовательского
    менеджера: только записи со статусом ACTIVE. Параметры GET:
    - date=ГГГГ-ММ-ДД — только брони на эту дату;
    - prop=идентификатор — брони конкретного предмета
      (фильтр по внешнему ключу prop_id);
    - production=идентификатор — брони под постановку;
    - sort=date|prop|production — поле сортировки, выбирается
      из заранее заданного словаря допустимых значений.

    Названия предмета и постановки подставляются из связанных
    моделей через annotate + F под прежними для шаблона
    именами prop_name и production_title. Список разбивается
    на страницы Paginator-ом: на странице 5 броней.
    """
    search_date = request.GET.get("date", "").strip()
    prop_id = request.GET.get("prop", "").strip()
    production_id = request.GET.get("production", "").strip()
    sort = request.GET.get("sort", "date")
    error = None

    reservations_list = Reservation.objects.active()

    if search_date:
        try:
            selected_date = datetime.strptime(
                search_date,
                "%Y-%m-%d",
            ).date()
        except ValueError:
            error = "Укажите корректную дату."
        else:
            reservations_list = reservations_list.filter(
                reservation_date=selected_date,
            )

    if prop_id.isdigit():
        reservations_list = reservations_list.filter(
            prop_id=int(prop_id),
        )
    if production_id.isdigit():
        reservations_list = reservations_list.filter(
            production_id=int(production_id),
        )

    reservations_list = (
        reservations_list
        .annotate(
            prop_name=F("prop__name"),
            production_title=F("production__title"),
        )
        .values(
            "id",
            "reservation_date",
            "prop_name",
            "production_title",
            "status",
        )
    )

    sort_fields = {
        "date": "reservation_date",
        "prop": "prop_name",
        "production": "production_title",
    }
    sort_field = sort_fields.get(sort, "reservation_date")
    reservations_list = reservations_list.order_by(sort_field, "id")

    # Пагинация применяется после фильтрации и сортировки:
    # страницы получают уже отобранный и упорядоченный список.
    # get_page возвращает первую страницу при некорректном
    # параметре и последнюю — при номере за границей.
    paginator = Paginator(reservations_list, 5)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {
        "reservations": page_obj,
        "page_obj": page_obj,
        "search_date": search_date,
        "selected_prop": prop_id,
        "selected_production": production_id,
        "sort": sort,
        "props": Prop.objects.order_by("name"),
        "productions": Production.objects.order_by("title"),
        "error": error,
    }
    return render(
        request,
        "reservations/reservation_list.html",
        context,
    )


def reservation_detail(
    request: HttpRequest,
    reservation_id: int,
) -> HttpResponse:
    """Карточка брони из ORM; 404, если бронирование не найдено.

    select_related загружает предмет, постановку и оформителя
    одним SQL-запросом: на карточке они доступны через
    внешние ключи без дополнительных обращений к базе.
    """
    reservation = get_object_or_404(
        Reservation.objects.select_related(
            "prop",
            "production",
            "reserved_by",
        ),
        pk=reservation_id,
    )
    context = {
        "reservation": reservation,
    }
    return render(
        request,
        "reservations/reservation_detail.html",
        context,
    )


def statistics(request: HttpRequest) -> HttpResponse:
    """Статистика: брони по предметам и по статусам.

    Запрос строится от модели Prop — предмет без броней
    остаётся в результате со значением 0 (аналог LEFT JOIN).
    Условие внутри Count(..., filter=Q(...)) учитывает только
    активные брони, не сужая исходный набор предметов.
    Aggregate сводит по всей выборке число броней каждого
    статуса: total, active, cancelled и completed.
    """
    statistics_data = (
        Prop.objects
        .annotate(
            reservations_count=Count(
                "reservations",
                filter=Q(
                    reservations__status=Reservation.Status.ACTIVE
                ),
            ),
            prop_name=F("name"),
        )
        .values(
            "prop_name",
            "reservations_count",
        )
        .order_by("-reservations_count", "prop_name")
    )
    stats = Reservation.objects.aggregate(
        total_reservations=Count("id"),
        active_reservations=Count(
            "id",
            filter=Q(status=Reservation.Status.ACTIVE),
        ),
        cancelled_reservations=Count(
            "id",
            filter=Q(status=Reservation.Status.CANCELLED),
        ),
        completed_reservations=Count(
            "id",
            filter=Q(status=Reservation.Status.COMPLETED),
        ),
    )
    context = {
        "statistics": statistics_data,
        "stats": stats,
    }
    return render(
        request,
        "reservations/statistics.html",
        context,
    )
