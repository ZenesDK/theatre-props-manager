"""Регистрация моделей приложения reservations в админ-зоне (ПР9)."""

from django.contrib import admin

from .models import Employee, Production, Reservation


@admin.register(Production)
class ProductionAdmin(admin.ModelAdmin):
    """Постановки: список и поиск по названию."""

    list_display = ("id", "title", "director", "premiere_date")
    search_fields = ["title", "director"]


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    """Сотрудники: список с поиском."""

    list_display = ("id", "full_name", "position")
    search_fields = ["full_name"]


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    """Брони: список с фильтрами по статусу и дате."""

    list_display = (
        "id",
        "prop",
        "production",
        "reservation_date",
        "reserved_by",
        "is_cancelled",
    )
    list_filter = ("is_cancelled", "reservation_date")
    date_hierarchy = "reservation_date"
