"""Модели Django приложения props (ПР9).

Сущности предметной области «театральный реквизит» описаны
классами Django: структура базы данных управляется миграциями,
а операции с записями выполняются через ORM.

Доменные классы ПР3 (пакет models/) сохранены как предыдущая
реализация предметной области и используются консольным
интерфейсом; веб-страницы начиная с ПР9 работают с моделями.
"""

from django.db import models


class Location(models.Model):
    """Локация хранения реквизита (склад, сцена, зал, мастерская)."""

    name = models.CharField(
        max_length=150,
        verbose_name="Название локации",
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Локация"
        verbose_name_plural = "Локации"

    def __str__(self) -> str:
        """Вернуть название локации."""
        return self.name


class Prop(models.Model):
    """Предмет театрального реквизита."""

    STATUS_STOCK = "на складе"
    STATUS_ISSUED = "выдан"
    STATUS_REPAIR = "в ремонте"
    STATUS_LOST = "утерян"
    STATUS_WRITTEN_OFF = "списан"

    STATUSES = [
        (STATUS_STOCK, "на складе"),
        (STATUS_ISSUED, "выдан"),
        (STATUS_REPAIR, "в ремонте"),
        (STATUS_LOST, "утерян"),
        (STATUS_WRITTEN_OFF, "списан"),
    ]

    inventory_number = models.CharField(
        "Инвентарный номер",
        max_length=50,
        unique=True,
    )
    name = models.CharField(
        "Название",
        max_length=200,
    )
    category = models.CharField(
        "Категория",
        max_length=100,
    )
    condition = models.CharField(
        "Состояние",
        max_length=100,
        help_text=(
            "Техническое состояние предмета: новое, хорошее, "
            "изношено, требует ремонта."
        ),
    )
    status = models.CharField(
        "Статус",
        max_length=50,
        choices=STATUSES,
        default=STATUS_STOCK,
        help_text=(
            "Этап жизненного цикла предмета: на складе, выдан, "
            "в ремонте, утерян, списан."
        ),
    )
    location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="props",
        null=True,
        blank=True,
        verbose_name="Локация хранения",
    )
    # Значение приходит из данных ПР1-ПР7, поэтому поле
    # заполняется явно, без auto_now_add: перенос сохраняет
    # исходное время добавления предмета.
    created_at = models.DateTimeField(
        "Время добавления",
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Предмет реквизита"
        verbose_name_plural = "Предметы реквизита"

    def __str__(self) -> str:
        """Вернуть представление «[инв. номер] название»."""
        return f"[{self.inventory_number}] {self.name}"

    def is_bookable(self) -> bool:
        """Предмет можно бронировать: не утерян и не списан."""
        return self.status not in (
            self.STATUS_LOST,
            self.STATUS_WRITTEN_OFF,
        )

    def is_available_on(self, booking_date) -> bool:
        """Предмет свободен на дату: бронируется и без активной брони.

        Отменённые и завершённые бронирования предмет не
        блокируют — они остаются в истории, но не мешают
        новым броням. Связанный менеджер prop.reservations
        наследует методы QuerySet, поэтому доступен active().
        """
        if not self.is_bookable():
            return False
        active = self.reservations.active().filter(
            reservation_date=booking_date,
        )
        return not active.exists()


class Movement(models.Model):
    """Запись журнала перемещений (выдача, возврат, ремонт и т.д.)."""

    movement_type = models.CharField(
        "Тип события",
        max_length=50,
    )
    prop = models.ForeignKey(
        Prop,
        on_delete=models.PROTECT,
        related_name="movements",
        verbose_name="Предмет",
    )
    # Локация и сотрудник на момент события могли быть
    # неизвестны, поэтому поля допускают NULL.
    location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="movements",
        null=True,
        blank=True,
        verbose_name="Локация",
    )
    employee = models.ForeignKey(
        "reservations.Employee",
        on_delete=models.PROTECT,
        related_name="movements",
        null=True,
        blank=True,
        verbose_name="Сотрудник",
    )
    purpose = models.TextField(
        "Цель события",
    )
    moved_at = models.DateTimeField(
        "Время события",
    )

    class Meta:
        ordering = ["-moved_at", "-id"]
        verbose_name = "Запись журнала перемещений"
        verbose_name_plural = "Журнал перемещений"

    def __str__(self) -> str:
        """Вернуть представление «тип: предмет (время)»."""
        return f"{self.movement_type}: {self.prop}"
