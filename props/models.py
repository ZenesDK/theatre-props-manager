"""Модели Django приложения props (ПР9).

Сущности предметной области «театральный реквизит» описаны
классами Django: структура базы данных управляется миграциями,
а операции с записями выполняются через ORM.

Доменные классы ПР3 (пакет models/) сохранены как предыдущая
реализация предметной области и используются консольным
интерфейсом; веб-страницы начиная с ПР9 работают с моделями.
"""

from django.db import models
from django.db.models import Case, Value, When
from django.urls import reverse
from django.utils.text import slugify
from unidecode import unidecode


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
    slug = models.SlugField(
        max_length=210,
        unique=True,
        editable=False,
        verbose_name="URL-идентификатор",
    )
    # Вычисляемое поле базы данных: значение хранится в таблице
    # и пересчитывается СУБД при изменении статуса предмета.
    # Дублирует на стороне базы правило метода is_bookable():
    # не годны к бронированию утерянные и списанные предметы.
    bookable = models.GeneratedField(
        expression=Case(
            When(
                status__in=[
                    STATUS_LOST,
                    STATUS_WRITTEN_OFF,
                ],
                then=Value(False),
            ),
            default=Value(True),
            output_field=models.BooleanField(),
        ),
        output_field=models.BooleanField(),
        db_persist=True,
        verbose_name="Годен к бронированию",
    )
    # Фото предмета загружается пользователем через форму
    # (ПР11). Файл хранится в медиакаталоге проекта
    # (MEDIA_ROOT/props/), в базе данных — путь к нему.
    # blank и null позволяют создать предмет без фотографии.
    photo = models.ImageField(
        upload_to="props/",
        blank=True,
        null=True,
        verbose_name="Фото предмета",
        help_text=(
            "Изображение предмета: сохраняется в медиакаталоге, "
            "на карточке показывается, если загружено."
        ),
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "Предмет реквизита"
        verbose_name_plural = "Предметы реквизита"

    def __str__(self) -> str:
        """Вернуть представление «[инв. номер] название»."""
        return f"[{self.inventory_number}] {self.name}"

    def get_absolute_url(self) -> str:
        """Вернуть URL подробной страницы предмета.

        reverse() находит маршрут по имени и подставляет
        slug текущего объекта, поэтому ссылки в шаблонах
        не зависят от ручного построения адресов.
        """
        return reverse(
            "props:prop_detail",
            kwargs={"slug": self.slug},
        )

    def save(self, *args, **kwargs):
        """Сформировать slug для нового предмета.

        Транслитерация нужна, потому что slugify не переводит
        кириллицу в латиницу; суффикс из первичного ключа
        защищает от совпадений у предметов с одинаковыми
        названиями. Уже заданный slug при сохранении
        не пересоздаётся: адрес страницы остаётся стабильным.
        """
        if not self.slug:
            transliterated_name = unidecode(self.name)
            base_slug = slugify(transliterated_name) or "prop"
            if self.pk:
                self.slug = f"{base_slug}-{self.pk}"
            else:
                # Новый объект ещё не имеет первичного ключа:
                # сохраняем дважды — сначала для получения pk,
                # затем для записи slug.
                super().save(*args, **kwargs)
                self.slug = f"{base_slug}-{self.pk}"
                super().save(update_fields=["slug"])
                return
        super().save(*args, **kwargs)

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
