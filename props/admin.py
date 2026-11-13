"""Административная панель приложения props (ПР10).

Для каждой модели настроен класс ModelAdmin: столбцы списка,
ссылки на карточку, поиск, фильтрация, сортировка, количество
записей на странице. Карточки предметов и локаций показывают
связанные объекты встроенными формами (inline); количество
активных броней предмета считается одной аннотацией, без
запроса на каждую строку списка.
"""

from django.contrib import admin
from django.db.models import Count, Q
from django.utils.html import format_html

from reservations.models import Reservation

from .models import Location, Movement, Prop


class ReservationInline(admin.TabularInline):
    """Активные записи броней на карточке предмета.

    Поле prop не включается в fields: оно подставляется
    автоматически по родительскому объекту карточки.
    """

    model = Reservation
    fields = (
        "production",
        "reservation_date",
        "reserved_by",
        "status",
    )
    extra = 0
    can_delete = False
    verbose_name_plural = "Бронирования предмета"


class MovementInline(admin.TabularInline):
    """Записи журнала перемещений на карточке предмета."""

    model = Movement
    fields = (
        "movement_type",
        "location",
        "employee",
        "moved_at",
        "purpose",
    )
    extra = 0
    can_delete = False
    verbose_name_plural = "Перемещения предмета"


class PropInline(admin.TabularInline):
    """Предметы, хранящиеся в локации (карточка локации)."""

    model = Prop
    fields = ("inventory_number", "name", "category", "status")
    extra = 0
    can_delete = False
    verbose_name_plural = "Предметы в локации"


class LocationMovementInline(admin.TabularInline):
    """Перемещения, связанные с локацией (карточка локации)."""

    model = Movement
    fields = ("prop", "movement_type", "employee", "moved_at")
    extra = 0
    can_delete = False
    verbose_name_plural = "Перемещения по локации"


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    """Локации: список, поиск и связанные объекты."""

    list_display = ("id", "name")
    list_display_links = ("name",)
    search_fields = ("name",)
    ordering = ("name",)
    list_per_page = 20
    readonly_fields = ("id",)
    inlines = (PropInline, LocationMovementInline)


@admin.register(Prop)
class PropAdmin(admin.ModelAdmin):
    """Предметы: список с редактированием состояния в таблице.

    Активные брони считаются аннотацией по всем предметам
    сразу: один SQL-запрос вместо запроса на каждую строку
    (устранение N+1, см. ПР10, п. 5.2.5.6 методички).
    """

    list_display = (
        "id",
        "inventory_number",
        "name",
        "category",
        "condition",
        "status",
        "location",
        "active_reservations_count",
        "site_link",
    )
    list_display_links = ("name",)
    list_editable = ("condition",)
    search_fields = ("name", "inventory_number", "category")
    list_filter = ("status", "category", "condition", "location")
    ordering = ("name",)
    list_per_page = 20
    readonly_fields = ("id",)
    list_select_related = ("location",)
    inlines = (ReservationInline, MovementInline)

    def get_queryset(self, request):
        """Дополнить список аннотацией числа активных броней."""
        queryset = super().get_queryset(request)
        return queryset.annotate(
            active_reservations=Count(
                "reservations",
                filter=Q(
                    reservations__status=Reservation.Status.ACTIVE
                ),
            ),
        )

    @admin.display(
        description="Активных броней",
        ordering="active_reservations",
    )
    def active_reservations_count(self, obj) -> int:
        """Вернуть число активных броней предмета."""
        return obj.active_reservations

    @admin.display(description="Страница на сайте")
    def site_link(self, obj):
        """Ссылка на публичную страницу предмета.

        URL берётся из метода модели get_absolute_url(),
        адрес не строится вручную.
        """
        return format_html(
            '<a href="{}" target="_blank">Открыть</a>',
            obj.get_absolute_url(),
        )


@admin.register(Movement)
class MovementAdmin(admin.ModelAdmin):
    """Журнал перемещений: поиск, фильтры, навигация по датам."""

    list_display = (
        "id",
        "movement_type",
        "prop",
        "location",
        "employee",
        "moved_at",
    )
    list_display_links = ("id",)
    search_fields = ("prop__name", "purpose", "movement_type")
    list_filter = ("movement_type", "location")
    date_hierarchy = "moved_at"
    ordering = ("-moved_at", "-id")
    list_per_page = 20
    readonly_fields = ("id",)
    list_select_related = ("prop", "location", "employee")
