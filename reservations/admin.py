"""Административная панель приложения reservations (ПР10).

Классы ModelAdmin для постановок, сотрудников и броней:
столбцы, ссылки, поиск (в том числе по связанным моделям
через двойное подчёркивание), фильтрация, сортировка,
пагинация админ-списка. Список броней использует
list_select_related, чтобы связанные объекты загружались
одним запросом, и массовые действия отмены и возврата.
"""

from django.contrib import admin, messages

from props.models import Movement

from .models import Employee, Production, Reservation


class ReservationInline(admin.TabularInline):
    """Брони на карточке постановки или сотрудника.

    Родительское поле (production или reserved_by)
    подставляется автоматически и в fields не включается:
    конкретные поля задаёт класс-наследник.
    """

    extra = 0
    can_delete = False


class ProductionReservationInline(ReservationInline):
    """Брони под постановку (карточка постановки)."""

    model = Reservation
    fields = (
        "prop",
        "reservation_date",
        "reserved_by",
        "status",
    )
    verbose_name_plural = "Бронирования под постановку"


class EmployeeReservationInline(ReservationInline):
    """Брони, оформленные сотрудником (карточка сотрудника)."""

    model = Reservation
    fields = (
        "prop",
        "production",
        "reservation_date",
        "status",
    )
    verbose_name_plural = "Оформленные брони"


class EmployeeMovementInline(admin.TabularInline):
    """Перемещения, выполненные сотрудником."""

    model = Movement
    fields = ("prop", "movement_type", "location", "moved_at")
    extra = 0
    can_delete = False
    verbose_name_plural = "Перемещения сотрудника"


@admin.register(Production)
class ProductionAdmin(admin.ModelAdmin):
    """Постановки: список, поиск и связанные брони."""

    list_display = ("id", "title", "director", "premiere_date")
    list_display_links = ("title",)
    search_fields = ("title", "director")
    list_filter = ("premiere_date",)
    ordering = ("title",)
    list_per_page = 20
    readonly_fields = ("id",)
    inlines = (ProductionReservationInline,)


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    """Сотрудники: список, поиск и связанные объекты."""

    list_display = ("id", "full_name", "position")
    list_display_links = ("full_name",)
    search_fields = ("full_name", "position")
    ordering = ("full_name",)
    list_per_page = 20
    readonly_fields = ("id",)
    inlines = (EmployeeReservationInline, EmployeeMovementInline)


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    """Брони: связанные объекты в списке и массовые действия.

    Поиск идёт по названиям предмета и постановки через
    двойное подчёркивание (синтаксис перехода по связи ORM).
    list_select_related загружает все связанные объекты
    одним SQL-запросом вместо запроса на каждую строку.
    """

    list_display = (
        "id",
        "prop",
        "production",
        "reserved_by",
        "prop_status",
        "reservation_date",
        "status",
    )
    list_display_links = ("id",)
    search_fields = ("prop__name", "production__title")
    list_filter = ("reservation_date", "status")
    date_hierarchy = "reservation_date"
    ordering = ("-reservation_date", "-id")
    list_per_page = 20
    readonly_fields = ("id",)
    list_select_related = ("prop", "production", "reserved_by")
    autocomplete_fields = ("prop", "production", "reserved_by")
    actions = ("cancel_selected", "restore_selected")

    @admin.display(
        description="Статус предмета",
        ordering="prop__status",
    )
    def prop_status(self, obj) -> str:
        """Показать статус предмета из связанной модели."""
        return obj.prop.status

    @admin.action(description="Отменить выбранные брони")
    def cancel_selected(self, request, queryset) -> None:
        """Отменить брони методом модели, сохранив историю."""
        count = 0
        for reservation in queryset:
            reservation.cancel()
            count += 1
        self.message_user(
            request,
            f"Отменено бронирований: {count}.",
            messages.SUCCESS,
        )

    @admin.action(description="Вернуть в активные")
    def restore_selected(self, request, queryset) -> None:
        """Вернуть брони в активные одним запросом update()."""
        updated = queryset.update(
            status=Reservation.Status.ACTIVE,
        )
        self.message_user(
            request,
            f"Возвращено бронирований: {updated}.",
            messages.SUCCESS,
        )
