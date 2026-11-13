"""Модели Django приложения reservations (ПР9).

Бронирование предмета под постановку, постановки репертуара
и сотрудники, оформляющие брони. Связи «многие к одному»
описаны внешними ключами ForeignKey: несколько броней
ссылаются на один предмет и одну постановку.
"""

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


class Reservation(models.Model):
    """Бронирование предмета под постановку на дату."""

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
    reservation_date = models.DateField(
        "Дата бронирования",
        help_text="Дата, на которую предмет нужен постановке.",
    )
    reserved_at = models.DateTimeField(
        "Время оформления",
    )
    is_cancelled = models.BooleanField(
        "Бронирование отменено",
        default=False,
    )

    class Meta:
        ordering = ["reservation_date", "id"]
        verbose_name = "Бронирование"
        verbose_name_plural = "Бронирования"

    def __str__(self) -> str:
        """Вернуть представление брони со статусом."""
        if self.is_cancelled:
            status = "ОТМЕНЕНО"
        else:
            status = "активно"
        return (
            f"№{self.pk} {self.reservation_date:%d.%m.%Y} — "
            f"{self.prop.name} ({status})"
        )

    def cancel(self) -> None:
        """Отменить бронирование, сохранив запись в истории."""
        self.is_cancelled = True
        self.save(update_fields=["is_cancelled"])
