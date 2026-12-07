"""Модели Django приложения reservations (ПР9).

Бронирование предмета под постановку, постановки репертуара
и сотрудники, оформляющие брони. Связи «многие к одному»
описаны внешними ключами ForeignKey: несколько броней
ссылаются на один предмет и одну постановку.
"""

from django.conf import settings
from django.db import models


class Production(models.Model):
    """Постановка репертуара, под которую бронируется реквизит."""

    title = models.CharField(
        "Название постановки",
        max_length=200,
    )
    director = models.CharField(
        "Режиссёр",
        max_length=200,
        null=True,
        blank=True,
    )
    premiere_date = models.DateField(
        "Дата премьеры",
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["premiere_date", "id"]
        verbose_name = "Постановка"
        verbose_name_plural = "Постановки"

    def __str__(self) -> str:
        """Вернуть название постановки."""
        return self.title


class Employee(models.Model):
    """Сотрудник театра (материально ответственное лицо)."""

    full_name = models.CharField(
        "Фамилия и имя",
        max_length=200,
    )
    position = models.CharField(
        "Должность",
        max_length=150,
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["full_name"]
        verbose_name = "Сотрудник"
        verbose_name_plural = "Сотрудники"

    def __str__(self) -> str:
        """Вернуть фамилию и имя сотрудника."""
        return self.full_name


class ReservationQuerySet(models.QuerySet):
    """Набор запросов к бронированиям по их статусам.

    Каждый метод возвращает уточнённый QuerySet и допускает
    цепочки вида Reservation.objects.active().for_date(...).
    objects.all() при этом по-прежнему возвращает все записи,
    включая отменённые: фильтр не спрятан в get_queryset().
    """

    def active(self):
        """Только активные бронирования."""
        return self.filter(status=self.model.Status.ACTIVE)

    def cancelled(self):
        """Только отменённые бронирования."""
        return self.filter(status=self.model.Status.CANCELLED)

    def completed(self):
        """Только завершённые бронирования."""
        return self.filter(status=self.model.Status.COMPLETED)

    def for_date(self, selected_date):
        """Бронирования на указанную дату."""
        return self.filter(reservation_date=selected_date)


class ReservationManager(
    models.Manager.from_queryset(ReservationQuerySet)
):
    """Менеджер бронирований с методами по статусам.

    Связанные менеджеры (prop.reservations и т.п.) наследуют
    методы QuerySet: prop.reservations.active() работает так же.
    """


class Reservation(models.Model):
    """Бронирование предмета под постановку на дату."""

    class Status(models.TextChoices):
        """Статусы жизненного цикла бронирования."""

        ACTIVE = "active", "Активно"
        CANCELLED = "cancelled", "Отменено"
        COMPLETED = "completed", "Завершено"

    prop = models.ForeignKey(
        "props.Prop",
        on_delete=models.PROTECT,
        related_name="reservations",
        verbose_name="Предмет",
    )
    production = models.ForeignKey(
        Production,
        on_delete=models.PROTECT,
        related_name="reservations",
        verbose_name="Постановка",
    )
    # Оформитель необязателен: бронь могла быть оформлена
    # без привязки к сотруднику.
    reserved_by = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        related_name="reservations",
        null=True,
        blank=True,
        verbose_name="Оформил",
    )
    # Пользователь-владелец брони (ПР14). Заполняется на стороне
    # сервера при создании брони из веб-интерфейса текущим
    # авторизованным пользователем. Поле необязательное:
    # исторические брони, перенесённые из базы ПР7 в ПР9,
    # сохраняются без владельца и остаются доступны в статистике
    # и административной панели.
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="reservations",
        null=True,
        blank=True,
        verbose_name="Пользователь",
    )
    reservation_date = models.DateField(
        "Дата бронирования",
        help_text="Дата, на которую предмет нужен постановке.",
    )
    reserved_at = models.DateTimeField(
        "Время оформления",
    )
    status = models.CharField(
        "Статус бронирования",
        max_length=12,
        choices=Status.choices,
        default=Status.ACTIVE,
        help_text=(
            "Жизненный цикл брони: активно, отменено, завершено."
        ),
    )

    objects = ReservationManager()

    class Meta:
        ordering = ["reservation_date", "id"]
        verbose_name = "Бронирование"
        verbose_name_plural = "Бронирования"
        # Пользовательское разрешение (ПР14): право отменять
        # любые брони, назначается группе «Менеджеры
        # бронирований» независимо от владения записью.
        # Полное имя разрешения складывается из имени приложения
        # и кодового имени: reservations.cancel_reservation.
        permissions = [
            ("cancel_reservation", "Может отменять любые бронирования"),
        ]

    def __str__(self) -> str:
        """Вернуть представление брони со статусом."""
        if self.status == self.Status.CANCELLED:
            status = "ОТМЕНЕНО"
        elif self.status == self.Status.COMPLETED:
            status = "завершено"
        else:
            status = "активно"
        return (
            f"№{self.pk} {self.reservation_date:%d.%m.%Y} — "
            f"{self.prop.name} ({status})"
        )

    def cancel(self) -> None:
        """Отменить бронирование, сохранив запись в истории."""
        self.status = self.Status.CANCELLED
        self.save(update_fields=["status"])
