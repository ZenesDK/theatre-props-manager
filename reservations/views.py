"""Страницы бронирований: список с фильтрами и сортировкой,
карточка брони, статистика.

Начиная с ПР9 данные получают средствами Django ORM:
модели Reservation, Production, Employee (приложение
reservations) и Prop (приложение props). Фильтрация по
внешним ключам выполняется без ручного JOIN, связанные
объекты загружаются select_related(), статистика строится
агрегатными функциями Count и Q. С ПР11 параметры фильтрации
проверяются формой ReservationFilterForm. Доменные классы
ПР3 и JSON-хранилище сохранены как предыдущая реализация
предметной области (консольный интерфейс).
"""

from django.core.paginator import Paginator
from django.db.models import Count, F, Q
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from props.models import Prop
from reservations.models import Reservation

from .forms import ReservationFilterForm, ReservationForm


def reservations(request: HttpRequest) -> HttpResponse:
    """Активные брони из ORM с фильтрацией через форму (ПР11).

    Активные брони выбираются методом active() пользовательского
    менеджера: только записи со статусом ACTIVE. Параметры GET
    (date, prop, production, sort) проверяются формой
    ReservationFilterForm: значения фильтрации извлекаются из
    cleaned_data только после успешной валидации, некорректные
    параметры не нарушают работу страницы.

    Фильтры применяются к выборке active(): дата, внешний ключ
    предмета (prop_id) и внешний ключ постановки
    (production_id). Названия предмета и постановки
    подставляются из связанных моделей через annotate + F под
    прежними для шаблона именами prop_name и production_title.
    Список разбивается на страницы Paginator-ом: на странице
    5 броней.
    """
    # Связанная форма (request.GET) проверяет параметры запроса;
    # без параметров форма несвязанная — страница открыта без фильтров.
    form = ReservationFilterForm(request.GET or None)
    # Результат проверки сохраняется один раз, чтобы не вызывать
    # is_valid() повторно на каждое условие фильтрации.
    form_valid = form.is_bound and form.is_valid()
    error = None
    if form.is_bound and not form_valid:
        error = "Проверьте введённые значения фильтров."

    # Значения фильтров по умолчанию: если форма не прошла проверку,
    # фильтрация по непроверенным значениям не выполняется.
    selected_date = None
    prop_id = None
    production_id = None
    sort = "date"
    if form_valid:
        selected_date = form.cleaned_data["date"]
        prop = form.cleaned_data["prop"]
        production = form.cleaned_data["production"]
        # Для фильтрации по внешним ключам нужны первичные ключи.
        prop_id = prop.pk if prop else None
        production_id = production.pk if production else None
        sort = form.cleaned_data["sort"] or "date"

    reservations_list = Reservation.objects.active()

    if selected_date:
        reservations_list = reservations_list.filter(
            reservation_date=selected_date,
        )

    if prop_id:
        reservations_list = reservations_list.filter(
            prop_id=prop_id,
        )
    if production_id:
        reservations_list = reservations_list.filter(
            production_id=production_id,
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
        "form": form,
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


def reservation_create(request: HttpRequest) -> HttpResponse:
    """Создание брони через ModelForm (ПР11).

    GET-запрос показывает пустую форму с сегодняшней датой
    в поле reservation_date (initial); POST-запрос проверяет
    отправленные данные и сохраняет новую запись. Статус новой
    брони не выбирается пользователем: модель задаёт ACTIVE
    по умолчанию.

    После проверки полей формой выполняется проверка
    занятости предмета (правило предметной области): активная
    бронь того же предмета на ту же дату запрещает создание,
    отменённые и завершённые брони не мешают. Ошибка добавляется
    как общая (add_error(None, ...)) — она относится
    к сочетанию предмета и даты, а не к отдельному полю.
    Служебное поле reserved_at (время оформления) задается
    сервером через save(commit=False) и не входит в форму.
    """
    if request.method == "POST":
        form = ReservationForm(request.POST)
        if form.is_valid():
            prop = form.cleaned_data["prop"]
            selected_date = form.cleaned_data["reservation_date"]
            if not prop.bookable:
                form.add_error(
                    None,
                    "Предмет не может быть забронирован: "
                    "он утерян или списан.",
                )
            elif Reservation.objects.active().filter(
                prop=prop,
                reservation_date=selected_date,
            ).exists():
                form.add_error(
                    None,
                    "Выбранный предмет уже забронирован "
                    "на эту дату.",
                )
            else:
                # commit=False: сначала получаем объект без записи
                # в базу, чтобы задать служебное поле, которое
                # пользователь формы не выбирает. Время оформления
                # проставляет сервер по часам проекта.
                reservation = form.save(commit=False)
                reservation.reserved_at = timezone.now()
                reservation.save()
                # Перенаправление после успешного сохранения:
                # повторное обновление страницы не отправит
                # форму повторно.
                return redirect("reservations:reservations")
    else:
        form = ReservationForm(
            initial={"reservation_date": timezone.now().date()},
        )
    context = {
        "form": form,
    }
    return render(
        request,
        "reservations/reservation_form.html",
        context,
    )


def reservation_update(
    request: HttpRequest,
    reservation_id: int,
) -> HttpResponse:
    """Редактирование активной брони через ModelForm (ПР11).

    Тот же класс ReservationForm, что и при создании,
    но существующий объект передаётся в параметре instance:
    форма заполняется текущими значениями, а form.save()
    обновляет запись вместо создания новой. Редактируются
    только активные брони — отменённые и завершённые нельзя
    изменить через прямой адрес (404).

    Проверка занятости исключает саму редактируемую запись
    (exclude по первичному ключу): без этого бронь считалась
    бы конфликтующей сама с собой при сохранении без изменений.
    """
    reservation = get_object_or_404(
        Reservation.objects.active(),
        pk=reservation_id,
    )
    if request.method == "POST":
        form = ReservationForm(
            request.POST,
            instance=reservation,
        )
        if form.is_valid():
            prop = form.cleaned_data["prop"]
            selected_date = form.cleaned_data["reservation_date"]
            if not prop.bookable:
                form.add_error(
                    None,
                    "Предмет не может быть забронирован: "
                    "он утерян или списан.",
                )
            elif Reservation.objects.active().filter(
                prop=prop,
                reservation_date=selected_date,
            ).exclude(
                pk=reservation.pk,
            ).exists():
                form.add_error(
                    None,
                    "Выбранный предмет уже забронирован "
                    "на эту дату.",
                )
            else:
                form.save()
                return redirect("reservations:reservations")
    else:
        form = ReservationForm(instance=reservation)
    context = {
        "form": form,
        "reservation": reservation,
    }
    return render(
        request,
        "reservations/reservation_form.html",
        context,
    )


@require_POST
def reservation_cancel(
    request: HttpRequest,
    reservation_id: int,
) -> HttpResponse:
    """Отмена активной брони через POST-запрос (ПР11).

    Отмена изменяет состояние данных, поэтому выполняется
    только методом POST: require_POST возвращает 405 на прямой
    GET-запрос к адресу отмены. Запись не удаляется (метод
    delete() не вызывается): cancel() модели меняет статус
    на CANCELLED и сохраняет запись — история броней
    сохраняется.

    Поиск ограничен активными бронями: повторная отмена уже
    отменённой или завершённой брони возвращает 404.
    """
    reservation = get_object_or_404(
        Reservation.objects.active(),
        pk=reservation_id,
    )
    # Метод модели меняет статус на CANCELLED
    # и сохраняет запись через update_fields.
    reservation.cancel()
    return redirect("reservations:reservations")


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
