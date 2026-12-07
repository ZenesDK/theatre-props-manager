"""Страницы реквизита: список с поиском, карточка (DetailView,
ПР13), поиск свободных предметов, журнал перемещений.

Начиная с ПР9 данные получают средствами Django ORM:
модели Location, Prop, Movement (приложение props) и
Reservation (приложение reservations). Структура базы
управляется миграциями, связанные объекты загружаются
через внешние ключи и select_related(). Доменные классы
ПР3 и JSON-хранилище сохранены как предыдущая реализация
предметной области (консольный интерфейс).
"""

from datetime import date, datetime

from django.db.models import Q
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.generic import DetailView

from props.models import Movement, Prop
from reservations.models import Reservation

from .forms import PropPhotoForm
from theaterprops.utils import DataMixin


def props(request: HttpRequest) -> HttpResponse:
    """Список предметов из ORM с поиском по названию и номеру.

    Параметр GET ?q= отбирает предметы, у которых подстрока
    встречается в названии или инвентарном номере (без учёта
    регистра). Без параметра возвращается весь каталог.
    """
    query = request.GET.get("q", "").strip()
    props_list = Prop.objects.all()
    if query:
        props_list = props_list.filter(
            Q(name__icontains=query)
            | Q(inventory_number__icontains=query)
        )
    props_list = props_list.order_by("name")
    context = {
        "props": props_list,
        "search_query": query,
    }
    return render(request, "props/prop_list.html", context)


class PropDetailView(DataMixin, DetailView):
    """Карточка предмета по URL-идентификатору (slug, ПР13).

    DetailView получает один объект по текстовому идентификатору:
    когда в маршруте есть параметр slug, класс выбирает объект
    по атрибутам slug_field и slug_url_kwarg вместо первичного
    ключа. Slug формируется моделью при сохранении (см. Prop.save)
    и состоит из транслитерированного названия и первичного
    ключа. 404 возвращается автоматически, когда предмета нет.

    Дополнительный контекст — доступность предмета на сегодня
    и ближайшая активная бронь — формируется в
    get_context_data(): заголовок страницы динамический,
    поэтому он добавляется через get_mixin_context() примеси.
    """

    model = Prop
    template_name = "props/prop_detail.html"
    context_object_name = "prop"
    # Поиск по slug: совпадает со значениями по умолчанию,
    # указан явно для наглядности настройки DetailView.
    slug_field = "slug"
    slug_url_kwarg = "slug"

    def get_queryset(self):
        """Загрузить локацию одним SQL-запросом (select_related)."""
        return Prop.objects.select_related("location")

    def get_context_data(self, **kwargs):
        """Дополнить контекст доступностью и ближайшей бронью.

        super().get_context_data(**kwargs) сохраняет стандартный
        контекст DetailView (объект под именем prop), затем
        get_mixin_context() примеси добавляет заголовок
        и вычисленные значения.
        """
        context = super().get_context_data(**kwargs)
        today = date.today()
        available = self.object.is_available_on(today)
        upcoming = (
            Reservation.objects.active()
            .filter(
                prop=self.object,
                reservation_date__gte=today,
            )
            .order_by("reservation_date", "id")
            .first()
        )
        return self.get_mixin_context(
            context,
            available=available,
            upcoming=upcoming,
            title=f"Предмет: {self.object.name}",
        )


def available(request: HttpRequest) -> HttpResponse:
    """Поиск предметов, свободных на выбранную дату.

    Дата приходит из формы параметром GET ?date=ГГГГ-ММ-ДД.
    Свободен предмет, у которого нет активной брони на дату
    (exclude по подзапросу) и который не утерян и не списан
    (exclude по статусу). Отменённые и завершённые брони
    не блокируют. Если дата не выбрана, запрос не выполняется:
    страница показывает только форму поиска.
    """
    search_date = request.GET.get("date", "").strip()
    props_list = []
    error = None
    if search_date:
        try:
            selected_date = datetime.strptime(
                search_date,
                "%Y-%m-%d",
            ).date()
        except ValueError:
            error = "Укажите корректную дату."
        else:
            busy_ids = Reservation.objects.active().filter(
                reservation_date=selected_date,
            ).values_list("prop_id", flat=True)
            props_list = (
                Prop.objects.exclude(pk__in=busy_ids)
                .exclude(
                    status__in=[
                        Prop.STATUS_LOST,
                        Prop.STATUS_WRITTEN_OFF,
                    ]
                )
                .order_by("name")
            )
    context = {
        "props": props_list,
        "search_date": search_date,
        "error": error,
    }
    return render(request, "props/available.html", context)


def prop_photo(request: HttpRequest, slug: str) -> HttpResponse:
    """Загрузка и замена фото предмета (ПР11).

    GET-запрос показывает форму с текущим файлом,
    POST-запрос передаёт в форму и данные, и файлы
    (request.FILES) — без файлов браузер не передаст
    изображение. Обязательное условие HTML-формы —
    enctype="multipart/form-data" в шаблоне. После успешной
    проверки form.save() сохраняет файл в медиакаталог
    (MEDIA_ROOT/props/) и путь к нему в поле photo.
    """
    prop = get_object_or_404(Prop, slug=slug)
    if request.method == "POST":
        form = PropPhotoForm(request.POST, request.FILES, instance=prop)
        if form.is_valid():
            form.save()
            return redirect("props:prop_detail", slug=prop.slug)
    else:
        form = PropPhotoForm(instance=prop)
    context = {
        "prop": prop,
        "form": form,
    }
    return render(request, "props/prop_photo_form.html", context)


def movements(request: HttpRequest) -> HttpResponse:
    """Журнал перемещений из ORM со связанными объектами.

    select_related загружает предмет, локацию и сотрудника
    одним SQL-запросом с объединением таблиц.
    """
    movements_list = Movement.objects.select_related(
        "prop",
        "location",
        "employee",
    ).order_by("-moved_at", "-id")
    context = {
        "movements": movements_list,
    }
    return render(request, "props/movements.html", context)
