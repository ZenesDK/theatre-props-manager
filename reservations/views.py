"""Страницы бронирований: список с фильтрами и сортировкой,
карточка брони, создание и редактирование, отмена, статистика.

Начиная с ПР13 основные представления переведены на классовую
основу (CBV): список — ReservationListView на базе ListView,
карточка — ReservationDetailView (DetailView), создание
и редактирование — ReservationCreateView и ReservationUpdateView
(CreateView/UpdateView). Повторяющиеся операции (заголовки,
пагинация, контекст) вынесены в примесь DataMixin
(theaterprops/utils.py). Формы и проверки ПР11 сохранены без
изменений: ReservationFilterForm, ReservationForm и правила
предметной области работают как раньше.

Начиная с ПР14 операции с бронями доступны только
авторизованным пользователям (LoginRequiredMixin у CBV,
@login_required у функциональной отмены), а выборка
ограничивается владельцем: get_queryset() фильтрует записи
по request.user, создающая бронь получает владельца на
стороне сервера в form_valid(), отмена ищет запись сразу
по идентификатору И пользователю (чужая бронь даёт 404).
Статистика и страницы предметов сохранили прежнюю
доступность.

Начиная с ПР9 данные получают средствами Django ORM:
модели Reservation, Production, Employee (приложение
reservations) и Prop (приложение props). Фильтрация по
внешним ключам выполняется без ручного JOIN, связанные
объекты загружаются select_related(), статистика строится
агрегатными функциями Count и Q.

Представления reservation_cancel и statistics остались
функциональными (FBV): отмена — POST-операция со сменой
статуса, а не типовая CBV-операция (DeleteView запрещён
предметной областью: записи не удаляются); статистика —
страница агрегатов, а не список объектов модели.
"""

from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.paginator import Paginator
from django.db.models import Count, F, Q
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import (
    CreateView,
    DetailView,
    ListView,
    UpdateView,
)

from props.models import Prop
from reservations.models import Reservation

from .forms import ReservationFilterForm, ReservationForm
from theaterprops.utils import DataMixin


def _check_reservation_rules(form, exclude_pk=None) -> bool:
    """Проверить правила предметной области после валидации полей.

    Вызывается из form_valid() представлений создания
    и редактирования. При нарушении правила ошибка добавляется
    формой как общая (add_error(None, ...)): она относится
    к сочетанию предмета и даты, а не к отдельному полю.

    Правила: негодный к бронированию предмет (признак bookable
    вычисляется СУБД, ПР10) запрещает бронь; активная бронь того
    же предмета на ту же дату запрещает повтор. Отменённые
    и завершённые брони не мешают. При редактировании сама
    запись исключается из проверки занятости (exclude по pk):
    без этого бронь считалась бы конфликтующей с самой собой.
    """
    prop = form.cleaned_data["prop"]
    if not prop.bookable:
        form.add_error(
            None,
            "Предмет не может быть забронирован: "
            "он утерян или списан.",
        )
        return False
    busy = Reservation.objects.active().filter(
        prop=prop,
        reservation_date=form.cleaned_data["reservation_date"],
    )
    if exclude_pk is not None:
        busy = busy.exclude(pk=exclude_pk)
    if busy.exists():
        form.add_error(
            None,
            "Выбранный предмет уже забронирован на эту дату.",
        )
        return False
    return True


class ReservationListView(LoginRequiredMixin, DataMixin, ListView):
    """Список активных броней текущего пользователя (ПР13, ПР14).

    LoginRequiredMixin требует авторизацию: гость
    перенаправляется на страницу входа (LOGIN_URL), а не
    видит чужие данные. Выборка ограничена владельцем:
    get_queryset() фильтрует активные брони по
    request.user, поэтому ни параметры формы, ни ручной
    адрес не добавят в список записи других пользователей.

    ListView получает список объектов и передаёт его в шаблон
    вместо ручного render(). Пагинация включается атрибутом
    paginate_by, унаследованным от примеси DataMixin (5 броней
    на странице). Логика фильтрации прежнего функционального
    представления сохранена: параметры GET проверяются формой
    ReservationFilterForm (ПР11).
    """

    model = Reservation
    template_name = "reservations/reservation_list.html"
    # Заголовок страницы задаётся примесью: title попадает
    # в контекст через extra_context без переопределения методов.
    title_page = "Бронирования"
    # paginate_by = 5 наследуется от DataMixin.

    def get_queryset(self):
        """Сформировать выборку активных броней с фильтрами.

        Связанная форма (request.GET) проверяет параметры запроса;
        без параметров форма несвязанная — страница открыта без
        фильтров. Результат проверки сохраняется в self, чтобы
        get_context_data() не вызывал is_valid() повторно.
        Названия предмета и постановки подставляются из связанных
        моделей через annotate + F под прежними для шаблона
        именами prop_name и production_title; values() оставляет
        только поля, необходимые шаблону.
        """
        form = ReservationFilterForm(self.request.GET or None)
        form_valid = form.is_bound and form.is_valid()
        self.filter_form = form
        if form.is_bound and not form_valid:
            self.filter_error = (
                "Проверьте введённые значения фильтров."
            )
        else:
            self.filter_error = None

        # Значения фильтров по умолчанию: если форма не прошла
        # проверку, фильтрация по непроверенным значениям
        # не выполняется.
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

        # Активные брони выбираются методом active()
        # пользовательского менеджера QuerySet (ПР10)
        # и ограничиваются текущим пользователем (ПР14):
        # владелец применяется к набору объектов, а не
        # к параметрам формы, поэтому подмена GET-параметров
        # не расширяет выборку.
        reservations_list = Reservation.objects.active().filter(
            user=self.request.user,
        )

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
        # Дополнительная сортировка по id обеспечивает стабильный
        # порядок записей при совпадающих значениях.
        return reservations_list.order_by(sort_field, "id")

    def paginate_queryset(self, queryset, page_size):
        """Мягкая пагинация — как get_page() в прежней реализации.

        Стандартный ListView возвращает 404, если параметр page
        некорректный или за границей диапазона. Прежнее поведение
        сохранено (ПР4, ПР11): get_page() возвращает первую
        страницу при некорректном номере и последнюю — при номере
        за границей. Возвращается тот же кортеж из четырёх значений,
        что и у базового paginate_queryset(): пагинатор, страница,
        объекты страницы и признак наличия других страниц.
        """
        paginator = Paginator(queryset, page_size)
        page = paginator.get_page(
            self.request.GET.get(self.page_kwarg),
        )
        return (
            paginator,
            page,
            page.object_list,
            page.has_other_pages(),
        )

    def get_context_data(self, **kwargs):
        """Дополнить стандартный контекст ListView данными шаблона.

        super().get_context_data(**kwargs) обязателен: он несёт
        стандартный контекст ListView — page_obj и object_list.
        Под прежним именем reservations передаётся объект страницы
        Page (так работало функциональное представление, шаблон
        использует и итерацию по странице, и page_obj для
        навигации). Форма фильтрации и сообщение об ошибке
        передаются как раньше.
        """
        context = super().get_context_data(**kwargs)
        context["reservations"] = context["page_obj"]
        context["form"] = self.filter_form
        context["error"] = self.filter_error
        return context


class ReservationDetailView(LoginRequiredMixin, DataMixin, DetailView):
    """Карточка брони текущего пользователя (ПР13, ПР14).

    DetailView самостоятельно получает один объект по первичному
    ключу из URL и передаёт его в шаблон; 404 возвращается
    автоматически, когда объекта нет. Маршрут карточки сохраняет
    прежнее имя параметра reservation_id, поэтому DetailView
    настроен атрибутом pk_url_kwarg — иначе класс искал бы
    в URL параметр с именем pk. select_related загружает предмет,
    постановку и оформителя одним SQL-запросом (перезагружаем
    get_queryset()).

    Разграничение доступа (ПР14): get_queryset() фильтрует
    записи по request.user, поэтому чужая бронь по прямой
    ссылке не найдётся в наборе — DetailView вернёт 404, а не
    откроет чужие данные.
    """

    model = Reservation
    template_name = "reservations/reservation_detail.html"
    context_object_name = "reservation"
    # Параметр маршрута называется reservation_id, а не pk.
    pk_url_kwarg = "reservation_id"

    def get_queryset(self):
        """Загрузить связанные объекты одним SQL-запросом.

        get_object() использует get_queryset(): на карточке
        связанные объекты доступны через внешние ключи без
        дополнительных обращений к базе. Фильтр по пользователю
        (ПР14) ограничивает набор бронями текущего пользователя.
        """
        return Reservation.objects.filter(
            user=self.request.user,
        ).select_related(
            "prop",
            "production",
            "reserved_by",
        )

    def get_context_data(self, **kwargs):
        """Передать динамический заголовок страницы через примесь.

        Заголовок содержит номер брони, поэтому формируется
        динамически: get_mixin_context() примеси добавляет его
        в стандартный контекст DetailView вместе с объектом.
        """
        context = super().get_context_data(**kwargs)
        return self.get_mixin_context(
            context,
            title=f"Бронирование №{self.object.pk}",
        )


class ReservationCreateView(LoginRequiredMixin, DataMixin, CreateView):
    """Создание брони классовым представлением (ПР13, ПР14).

    CreateView обеспечивает стандартный цикл обработки формы:
    GET показывает пустую форму, POST проверяет данные и создаёт
    объект. Форма ReservationForm и проверки полей ПР11
    сохранены: классу достаточно атрибутов model, form_class
    и template_name. Начальное значение даты задаётся
    get_initial(). Статус новой брони не выбирается
    пользователем: модель задаёт ACTIVE по умолчанию.

    Владелец брони (ПР14) назначается в form_valid() на стороне
    сервера: form.instance.user = self.request.user выполняется
    до сохранения, значение из браузера не используется —
    пользователь не может передать чужой идентификатор владельца.

    Правила предметной области (негодный предмет, занятость
    предмета на дату) проверяются в form_valid() после
    успешной валидации полей; при нарушении ошибка добавляется
    формой как общая и карточка не сохраняется. Служебное поле
    reserved_at проставляется сервером.
    """

    model = Reservation
    form_class = ReservationForm
    template_name = "reservations/reservation_form.html"
    context_object_name = "reservation"
    # reverse_lazy: URL вычисляется при первом использовании,
    # когда маршруты уже загружены.
    success_url = reverse_lazy("reservations:reservations")
    title_page = "Создание брони"

    def get_initial(self):
        """Подставить сегодняшнюю дату в пустую форму (как в ПР11)."""
        initial = super().get_initial()
        initial["reservation_date"] = timezone.now().date()
        return initial

    def form_valid(self, form):
        """Назначить владельца, проверить правила и сохранить бронь.

        Владелец назначается первым (ПР14): form.instance.user
        = self.request.user до super().form_valid(form). Затем
        super().form_valid(form) выполняет form.save()
        и перенаправление на success_url. Перед сохранением в форму
        добавляются общие ошибки правил, если они нарушены, —
        тогда вызывается form_invalid(): карточка не сохраняется,
        шаблон перерисовывается с сообщениями.
        """
        # Владелец брони - текущий авторизованный пользователь;
        # значение из формы не используется.
        form.instance.user = self.request.user
        if not _check_reservation_rules(form):
            return self.form_invalid(form)
        # Время оформления задаёт сервер по часам проекта;
        # в форму поле не входит.
        form.instance.reserved_at = timezone.now()
        return super().form_valid(form)


class ReservationUpdateView(LoginRequiredMixin, DataMixin, UpdateView):
    """Редактирование активной брони её владельцем (ПР13, ПР14).

    UpdateView работает с существующим объектом: форма
    заполняется текущими значениями (instance), а form.save()
    обновляет запись вместо создания новой. Редактируются только
    активные брони текущего пользователя: get_queryset()
    возвращает active().filter(user=request.user), поэтому
    get_object() вернёт 404 для отменённой и завершённой брони,
    несуществующего номера или чужой записи — прежняя проверка
    get_object_or_404 сохранена средствами CBV и дополнена
    проверкой владельца (ПР14).

    Проверка занятости исключает саму редактируемую запись,
    сохранение без изменений исторической даты работает как
    в ПР11. Форма, правила предметной области и перенаправление
    после успеха не изменились.
    """

    model = Reservation
    form_class = ReservationForm
    template_name = "reservations/reservation_form.html"
    context_object_name = "reservation"
    success_url = reverse_lazy("reservations:reservations")
    # Параметр маршрута reservation_id, а не pk (см. DetailView).
    pk_url_kwarg = "reservation_id"

    def get_queryset(self):
        """Ограничить выборку активными бронями владельца.

        Отменённая, завершённая или чужая (ПР14) бронь
        даёт 404 вместо страницы редактирования.
        """
        return Reservation.objects.active().filter(
            user=self.request.user,
        )

    def form_valid(self, form):
        """Проверить правила предметной области и сохранить запись.

        При редактировании сама запись исключается из проверки
        занятости (exclude по pk внутри _check_reservation_rules).
        """
        if not _check_reservation_rules(
            form,
            exclude_pk=self.object.pk,
        ):
            return self.form_invalid(form)
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        """Передать динамический заголовок с номером брони."""
        context = super().get_context_data(**kwargs)
        return self.get_mixin_context(
            context,
            title=f"Редактирование брони №{self.object.pk}",
        )


@login_required
@require_POST
def reservation_cancel(
    request: HttpRequest,
    reservation_id: int,
) -> HttpResponse:
    """Отмена активной брони её владельцем через POST (ПР11, ПР14).

    Отмена изменяет состояние данных, поэтому выполняется
    только методом POST: require_POST возвращает 405 на прямой
    GET-запрос к адресу отмены. Декоратор login_required стоит
    внешним (над require_POST): неавторизованный пользователь
    сначала перенаправляется на страницу входа, а не получает
    405. Запись не удаляется (метод delete() не вызывается):
    cancel() модели меняет статус на CANCELLED и сохраняет
    запись — история броней сохраняется. Представление осталось
    функциональным: типовой DeleteView выполняет удаление, что
    запрещено правилами предметной области.

    Поиск ограничен одновременно активными бронями и записями
    текущего пользователя (ПР14): get_object_or_404() принимает
    условия pk=reservation_id и user=request.user — отменить
    чужую бронь невозможно, обращение к чужому идентификатору
    возвращает 404. Повторная отмена уже отменённой или
    завершённой брони также даёт 404.
    """
    reservation = get_object_or_404(
        Reservation.objects.active(),
        pk=reservation_id,
        user=request.user,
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

    Представление осталось функциональным (FBV): страница
    показывает агрегаты по двум запросам, а не список объектов
    одной модели, поэтому ни один встроенный класс CBV
    не описывает её задачу напрямую.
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
