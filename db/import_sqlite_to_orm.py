"""Перенос данных из базы ПР7 в базу Django средствами ORM (ПР9).

Стратегия перехода — вариант 2 методички: исходная база
data/theatre_props.sqlite остаётся источником данных и не
изменяется, Django работает с базой db.sqlite3, в которой
уже применены миграции моделей (см. commits PR9).

Скрипт читает записи из исходных таблиц и создаёт их в
целевой базе методом update_or_create() с сохранением
исходных идентификаторов и связей. Порядок переноса —
по внешним ключам: сначала справочники (локации, постановки,
сотрудники), затем предметы, брони и журнал перемещений.

Запуск из корня проекта (после python manage.py migrate):
    python db/import_sqlite_to_orm.py
"""

import os
import sqlite3
import sys
from datetime import date, datetime
from pathlib import Path

import django
from django.db import transaction

BASE_DIR = Path(__file__).resolve().parent.parent

SOURCE_DB = BASE_DIR / "data" / "theatre_props.sqlite"

sys.path.insert(0, str(BASE_DIR))

os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE",
    "theaterprops.settings",
)

django.setup()

# Модели импортируются только после инициализации Django.
from props.models import Location, Movement, Prop  # noqa: E402
from reservations.models import (  # noqa: E402
    Employee,
    Production,
    Reservation,
)


def optional_date(value: str | None) -> date | None:
    """Преобразовать строку ISO-формата в дату (или None)."""
    return date.fromisoformat(value) if value else None


def optional_datetime(value: str | None) -> datetime | None:
    """Преобразовать строку ISO-формата в время (или None)."""
    return datetime.fromisoformat(value) if value else None


def transfer_locations(connection: sqlite3.Connection) -> None:
    """Перенести локации, сохраняя идентификаторы."""
    rows = connection.execute(
        "SELECT id, name FROM locations ORDER BY id"
    ).fetchall()
    for row in rows:
        Location.objects.update_or_create(
            pk=row["id"],
            defaults={"name": row["name"]},
        )


def transfer_productions(connection: sqlite3.Connection) -> None:
    """Перенести постановки с преобразованием даты премьеры."""
    rows = connection.execute(
        """
        SELECT id, title, director, premiere_date
        FROM productions
        ORDER BY id
        """
    ).fetchall()
    for row in rows:
        Production.objects.update_or_create(
            pk=row["id"],
            defaults={
                "title": row["title"],
                "director": row["director"],
                "premiere_date": optional_date(row["premiere_date"]),
            },
        )


def transfer_employees(connection: sqlite3.Connection) -> None:
    """Перенести сотрудников."""
    rows = connection.execute(
        "SELECT id, full_name, position FROM employees ORDER BY id"
    ).fetchall()
    for row in rows:
        Employee.objects.update_or_create(
            pk=row["id"],
            defaults={
                "full_name": row["full_name"],
                "position": row["position"],
            },
        )


def transfer_props(connection: sqlite3.Connection) -> None:
    """Перенести предметы с преобразованием времени добавления."""
    rows = connection.execute(
        """
        SELECT id, inventory_number, name, category, condition,
               status, location_id, created_at
        FROM props
        ORDER BY id
        """
    ).fetchall()
    for row in rows:
        Prop.objects.update_or_create(
            pk=row["id"],
            defaults={
                "inventory_number": row["inventory_number"],
                "name": row["name"],
                "category": row["category"],
                "condition": row["condition"],
                "status": row["status"],
                "location_id": row["location_id"],
                "created_at": optional_datetime(row["created_at"]),
            },
        )


def transfer_reservations(connection: sqlite3.Connection) -> None:
    """Перенести брони: признак отмены ПР7 — в статус (ПР10).

    В исходной базе отменённость хранится булевым полем
    is_cancelled, в Django-модели — полем status со значениями
    TextChoices: активная бронь получает ACTIVE, отменённая —
    CANCELLED.
    """
    rows = connection.execute(
        """
        SELECT id, prop_id, production_id, reserved_by_id,
               reservation_date, reserved_at, is_cancelled
        FROM reservations
        ORDER BY id
        """
    ).fetchall()
    for row in rows:
        status = (
            Reservation.Status.CANCELLED
            if row["is_cancelled"]
            else Reservation.Status.ACTIVE
        )
        Reservation.objects.update_or_create(
            pk=row["id"],
            defaults={
                "prop_id": row["prop_id"],
                "production_id": row["production_id"],
                "reserved_by_id": row["reserved_by_id"],
                "reservation_date": date.fromisoformat(
                    row["reservation_date"]
                ),
                "reserved_at": optional_datetime(row["reserved_at"]),
                "status": status,
            },
        )


def transfer_movements(connection: sqlite3.Connection) -> None:
    """Перенести журнал перемещений."""
    rows = connection.execute(
        """
        SELECT id, prop_id, movement_type, location_id,
               employee_id, purpose, moved_at
        FROM movements
        ORDER BY id
        """
    ).fetchall()
    for row in rows:
        Movement.objects.update_or_create(
            pk=row["id"],
            defaults={
                "prop_id": row["prop_id"],
                "movement_type": row["movement_type"],
                "location_id": row["location_id"],
                "employee_id": row["employee_id"],
                "purpose": row["purpose"],
                "moved_at": optional_datetime(row["moved_at"]),
            },
        )


def main() -> None:
    """Перенести все данные одной транзакцией."""
    if not SOURCE_DB.exists():
        raise FileNotFoundError(
            f"Исходная база не найдена: {SOURCE_DB}"
        )

    with sqlite3.connect(SOURCE_DB) as connection:
        connection.row_factory = sqlite3.Row

        # Одна транзакция: при ошибке частичный перенос
        # не сохранится.
        with transaction.atomic():
            transfer_locations(connection)
            transfer_productions(connection)
            transfer_employees(connection)
            transfer_props(connection)
            transfer_reservations(connection)
            transfer_movements(connection)

    print("Перенос данных завершён.")
    print(f"Локаций: {Location.objects.count()}")
    print(f"Постановок: {Production.objects.count()}")
    print(f"Сотрудников: {Employee.objects.count()}")
    print(f"Предметов: {Prop.objects.count()}")
    print(f"Бронирований: {Reservation.objects.count()}")
    print(f"Записей журнала: {Movement.objects.count()}")


if __name__ == "__main__":
    main()
