"""Административная панель приложения users (ПР14).

Пользовательская модель регистрируется с наследованием
от стандартного UserAdmin: встроенный класс уже умеет
работать с паролями (хеширование, смену), правами,
группами и датами входа. К нему добавляются поле name,
столбцы списка пользователей, поиск и инлайн броней.
"""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from reservations.models import Reservation

from .models import User


class UserReservationInline(admin.TabularInline):
    """Брони пользователя на его карточке в админ-зоне.

    Родительское поле user подставляется автоматически
    и в fields не включается. can_delete = False: бронь
    не удаляется, а отменяется сменой статуса (правила
    предметной области ПР9).
    """

    model = Reservation
    fields = (
        "prop",
        "production",
        "reservation_date",
        "status",
    )
    extra = 0
    can_delete = False
    verbose_name_plural = "Бронирования пользователя"


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    """Учётные записи TheaterProps на базе UserAdmin.

    list_display расширен полем name, поиск выполняется
    по логину, отображаемому имени и почте; сортировка
    списка - по имени. fieldsets и add_fieldsets дополняются
    секцией «Дополнительная информация»: поле name задаётся
    при создании и редактировании учётной записи.
    """

    list_display = (
        "id",
        "username",
        "name",
        "email",
        "is_staff",
        "is_active",
    )

    list_display_links = ("id", "name")

    search_fields = ("username", "name", "email")
    ordering = ("name",)
    list_per_page = 20

    inlines = (UserReservationInline,)

    fieldsets = UserAdmin.fieldsets + (
        ("Дополнительная информация", {
            "fields": ("name",),
        }),
    )

    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Дополнительная информация", {
            "fields": ("name", "email"),
        }),
    )
