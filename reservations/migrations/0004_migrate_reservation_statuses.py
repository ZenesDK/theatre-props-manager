"""Перенос значений is_cancelled в поле status (ПР10).

Данные существующих броней преобразуются до удаления
старого булева поля: отменённые брони получают статус
cancelled, все остальные — active.
"""

from django.db import migrations


def migrate_reservation_statuses(apps, schema_editor):
    """Перенести признак отмены в новый статус."""
    # Историческая модель соответствует состоянию базы
    # на момент миграции.
    Reservation = apps.get_model("reservations", "Reservation")
    # Сохраняем сведения об отменённых бронированиях.
    Reservation.objects.filter(
        is_cancelled=True,
    ).update(
        status="cancelled",
    )
    # Все остальные существующие брони считаем активными.
    Reservation.objects.filter(
        is_cancelled=False,
    ).update(
        status="active",
    )


def reverse_reservation_statuses(apps, schema_editor):
    """Восстановить булево поле при откате миграции."""
    Reservation = apps.get_model("reservations", "Reservation")
    Reservation.objects.filter(
        status="cancelled",
    ).update(
        is_cancelled=True,
    )
    Reservation.objects.exclude(
        status="cancelled",
    ).update(
        is_cancelled=False,
    )


class Migration(migrations.Migration):

    dependencies = [
        ("reservations", "0003_reservation_status"),
    ]

    operations = [
        migrations.RunPython(
            migrate_reservation_statuses,
            reverse_reservation_statuses,
        ),
    ]
