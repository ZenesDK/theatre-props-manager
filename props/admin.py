"""Регистрация моделей приложения props в админ-зоне (ПР9)."""

from django.contrib import admin

from .models import Location, Movement, Prop


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    """Локации: список и поиск по названию."""

    list_display = ("id", "name")
    search_fields = ["name"]


@admin.register(Prop)
class PropAdmin(admin.ModelAdmin):
    """Предметы: список с фильтрами и поиском."""

    list_display = (
        "id",
        "inventory_number",
        "name",
        "category",
        "condition",
        "status",
        "location",
    )
    list_filter = ("status", "category", "location")
    search_fields = ["name", "inventory_number"]


@admin.register(Movement)
class MovementAdmin(admin.ModelAdmin):
    """Журнал перемещений: последние события сверху."""

    list_display = (
        "id",
        "movement_type",
        "prop",
        "location",
        "employee",
        "moved_at",
    )
    list_filter = ("movement_type",)
    search_fields = ["prop__name", "purpose"]
