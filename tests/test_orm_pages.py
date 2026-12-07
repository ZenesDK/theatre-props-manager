"""Тесты слоя Django ORM и страниц проекта (ПР9).

Проверяют модели, связи, ORM-запросы и пользовательские
сценарии ПР5-ПР9: списки, поиск, фильтрация, сортировка,
пагинация, статистика и обработка ошибок. Данные создаются
моделями Django в тестовой базе; исходные JSON-файлы и
data/theatre_props.sqlite не используются.

С ПР14 страницы броней доступны только авторизованному
пользователю и показывают его собственные записи: фикстуры
создают учётную запись user, владельцем броней назначается
именно она, а тесты страниц выполняются после force_login().
"""

import datetime

from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist
from django.db.models import ProtectedError
from django.test import TestCase

from props.models import Location, Movement, Prop
from reservations.models import (
    Employee,
    Production,
    Reservation,
)

User = get_user_model()


class OrmDataMixin:
    """Общие данные для тестов ORM и страниц.

    Mixin без тестовых методов: классы-наследники вызывают
    super().setUpTestData() и получают одни и те же записи.
    Идентификаторы не фиксируются: в тестах используются
    первичные ключи созданных объектов.

    Пользователь user (ПР14) - владелец броней в фикстурах:
    страницы списка, карточки, создания и редактирования
    открыты только ему (классы наследуют LoginRequiredMixin).
    """

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="rekvizitor",
            password="Parol-2026-kremlin",
            name="Анна Реквизитор",
            email="rekvizitor@example.com",
        )
        cls.location = Location.objects.create(name="Склад №1")
        cls.production = Production.objects.create(
            title="Гроза",
            director="Островский А. Н.",
            premiere_date=datetime.date(2026, 9, 1),
        )
        cls.other_production = Production.objects.create(
            title="Вишнёвый сад",
            premiere_date=datetime.date(2026, 8, 15),
        )
        cls.employee = Employee.objects.create(
            full_name="Иванов И. И.",
            position="реквизитор",
        )
        cls.prop = Prop.objects.create(
            inventory_number="ТР-001",
            name="Кубок",
            category="бутафория",
            condition="хорошее",
            status=Prop.STATUS_STOCK,
            location=cls.location,
            created_at=datetime.datetime(2026, 1, 10, 9, 0, 0),
        )
        cls.issued_prop = Prop.objects.create(
            inventory_number="ТР-002",
            name="Шпага",
            category="оружие",
            condition="новое",
            status=Prop.STATUS_ISSUED,
            location=cls.location,
            created_at=datetime.datetime(2026, 1, 11, 9, 0, 0),
        )
        cls.lost_prop = Prop.objects.create(
            inventory_number="ТР-003",
            name="Трон",
            category="мебель",
            condition="изношено",
            status=Prop.STATUS_LOST,
            created_at=datetime.datetime(2026, 1, 12, 9, 0, 0),
        )
        cls.repair_prop = Prop.objects.create(
            inventory_number="ТР-004",
            name="Плащ",
            category="костюм",
            condition="требует ремонта",
            status=Prop.STATUS_REPAIR,
            created_at=datetime.datetime(2026, 1, 13, 9, 0, 0),
        )
        cls.reservation = Reservation.objects.create(
            prop=cls.prop,
            production=cls.production,
            reserved_by=cls.employee,
            user=cls.user,
            reservation_date=datetime.date(2030, 5, 1),
            reserved_at=datetime.datetime(2026, 9, 20, 10, 0, 0),
        )
        cls.cancelled = Reservation.objects.create(
            prop=cls.prop,
            production=cls.other_production,
            user=cls.user,
            reservation_date=datetime.date(2030, 5, 2),
            reserved_at=datetime.datetime(2026, 9, 20, 11, 0, 0),
            status=Reservation.Status.CANCELLED,
        )
        cls.movement = Movement.objects.create(
            prop=cls.prop,
            movement_type="выдача",
            location=cls.location,
            employee=cls.employee,
            purpose="репетиция спектакля",
            moved_at=datetime.datetime(2026, 10, 4, 9, 30, 0),
        )


class OrmModelTests(OrmDataMixin, TestCase):
    """Модели, связи и методы моделей."""

    def test_prop_str(self):
        self.assertEqual(str(self.prop), "[ТР-001] Кубок")

    def test_location_str(self):
        self.assertEqual(str(self.location), "Склад №1")

    def test_reservation_str_active_and_cancelled(self):
        self.assertIn("активно", str(self.reservation))
        self.assertIn("ОТМЕНЕНО", str(self.cancelled))

    def test_prop_is_bookable(self):
        self.assertTrue(self.prop.is_bookable())
        self.assertTrue(self.repair_prop.is_bookable())
        self.assertFalse(self.lost_prop.is_bookable())

    def test_prop_is_available_on(self):
        busy = datetime.date(2030, 5, 1)
        free = datetime.date(2030, 5, 3)
        self.assertFalse(self.prop.is_available_on(busy))
        self.assertTrue(self.prop.is_available_on(free))

    def test_cancelled_reservation_does_not_block(self):
        cancelled_date = datetime.date(2030, 5, 2)
        self.assertTrue(self.prop.is_available_on(cancelled_date))

    def test_lost_prop_is_never_available(self):
        any_date = datetime.date(2030, 5, 1)
        self.assertFalse(self.lost_prop.is_available_on(any_date))

    def test_cancel_method_saves_state(self):
        self.reservation.cancel()
        self.reservation.refresh_from_db()
        self.assertEqual(
            self.reservation.status,
            Reservation.Status.CANCELLED,
        )

    def test_default_status_is_active(self):
        # Бронь создана в данных без явного статуса:
        # по умолчанию применяется ACTIVE.
        self.assertEqual(
            self.reservation.status,
            Reservation.Status.ACTIVE,
        )

    def test_manager_status_filters(self):
        # active/cancelled/completed возвращают только свои
        # записи; сумма статусов равна общему числу броней.
        total = Reservation.objects.count()
        active = Reservation.objects.active().count()
        cancelled = Reservation.objects.cancelled().count()
        completed = Reservation.objects.completed().count()
        self.assertEqual(active + cancelled + completed, total)
        self.assertGreaterEqual(active, 1)
        self.assertGreaterEqual(cancelled, 1)

    def test_manager_for_date_and_chaining(self):
        selected = datetime.date(2030, 5, 1)
        found = Reservation.objects.active().for_date(selected)
        self.assertEqual(found.count(), 1)
        self.assertEqual(
            found.first().prop.name,
            "Кубок",
        )
        # На дату отменённой брони active() не находит записей
        # в связке с предметом без других активных броней.
        empty_date = datetime.date(2030, 5, 2)
        cancelled_only = Reservation.objects.for_date(
            empty_date,
        )
        self.assertEqual(
            cancelled_only.first().status,
            Reservation.Status.CANCELLED,
        )

    def test_related_manager_has_query_methods(self):
        # Связанный менеджер наследует методы QuerySet:
        # prop.reservations.active() работает так же.
        active_dates = [
            item.reservation_date
            for item in self.prop.reservations.active()
        ]
        self.assertIn(datetime.date(2030, 5, 1), active_dates)
        self.assertNotIn(datetime.date(2030, 5, 2), active_dates)

    def test_slug_generated_with_pk_suffix(self):
        # Slug состоит из транслитерированного названия
        # и первичного ключа: только латиница, цифры и дефисы.
        slug = self.prop.slug
        self.assertTrue(slug)
        self.assertTrue(slug.endswith(f"-{self.prop.pk}"))
        self.assertEqual(
            slug,
            f"{slug.rstrip('-0123456789')}-{self.prop.pk}",
        )

    def test_slug_unique_for_same_names(self):
        # Два предмета с одинаковым названием получают
        # разные slugs за счёт суффикса первичного ключа.
        first = Prop.objects.create(
            inventory_number="ТР-010",
            name="Палка",
            category="прочее",
            condition="новое",
            status=Prop.STATUS_STOCK,
            created_at=datetime.datetime(2026, 2, 1, 9, 0, 0),
        )
        second = Prop.objects.create(
            inventory_number="ТР-011",
            name="Палка",
            category="прочее",
            condition="новое",
            status=Prop.STATUS_STOCK,
            created_at=datetime.datetime(2026, 2, 1, 9, 5, 0),
        )
        self.assertNotEqual(first.slug, second.slug)

    def test_get_absolute_url_uses_slug(self):
        url = self.prop.get_absolute_url()
        self.assertEqual(url, f"/props/{self.prop.slug}/")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Кубок")

    def test_bookable_generated_field(self):
        # Вычисляемое поле базы данных повторяет is_bookable():
        # утерянные и списанные предметы не годны к бронированию.
        self.assertTrue(self.prop.bookable)
        self.assertFalse(self.lost_prop.bookable)
        # После смены статуса СУБД пересчитывает значение.
        self.prop.status = Prop.STATUS_WRITTEN_OFF
        self.prop.save()
        self.prop.refresh_from_db()
        self.assertFalse(self.prop.bookable)

    def test_forward_relations(self):
        self.assertEqual(self.reservation.prop.name, "Кубок")
        self.assertEqual(
            self.reservation.production.title,
            "Гроза",
        )
        self.assertEqual(
            self.reservation.reserved_by.full_name,
            "Иванов И. И.",
        )
        self.assertEqual(
            self.movement.location.name,
            "Склад №1",
        )

    def test_backward_relations(self):
        self.assertEqual(self.prop.reservations.count(), 2)
        self.assertEqual(self.location.props.count(), 2)
        self.assertEqual(self.prop.movements.count(), 1)
        self.assertIn(self.reservation, self.prop.reservations.all())

    def test_ordering(self):
        props = list(Prop.objects.all())
        names = [item.name for item in props]
        self.assertEqual(names, sorted(names))
        productions = list(Production.objects.all())
        self.assertEqual(productions[0].title, "Вишнёвый сад")

    def test_select_related_single_query(self):
        with self.assertNumQueries(1):
            reservation = Reservation.objects.select_related(
                "prop",
                "production",
                "reserved_by",
            ).get(pk=self.reservation.pk)
            reservation.prop.name
            reservation.production.title
            reservation.reserved_by.full_name

    def test_on_delete_protect(self):
        with self.assertRaises(ProtectedError):
            self.prop.delete()
        with self.assertRaises(ProtectedError):
            self.employee.delete()

    def test_get_raises_when_missing(self):
        with self.assertRaises(ObjectDoesNotExist):
            Prop.objects.get(inventory_number="ТР-999")


class PropsPageTests(OrmDataMixin, TestCase):
    """Страницы приложения props на ORM."""

    def test_props_list(self):
        response = self.client.get("/props/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Всего предметов: 4")
        self.assertContains(response, "Кубок")
        self.assertContains(response, "Шпага")

    def test_props_search_by_name(self):
        response = self.client.get("/props/?q=Кубок")
        names = [prop.name for prop in response.context["props"]]
        self.assertEqual(names, ["Кубок"])

    def test_props_search_by_inventory_number(self):
        response = self.client.get("/props/?q=ТР-003")
        names = [prop.name for prop in response.context["props"]]
        self.assertEqual(names, ["Трон"])

    def test_props_search_empty_result(self):
        response = self.client.get("/props/?q=абракадабра")
        self.assertContains(response, "ничего не найдено")
        self.assertEqual(len(response.context["props"]), 0)

    def test_prop_detail(self):
        response = self.client.get(self.prop.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Кубок")
        self.assertContains(response, "ТР-001")
        self.assertContains(response, "Склад №1")

    def test_prop_detail_not_found(self):
        response = self.client.get("/props/ne-bylo-takogo/")
        self.assertEqual(response.status_code, 404)

    def test_available_without_date(self):
        response = self.client.get("/props/available/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Дата:")
        self.assertEqual(len(response.context["props"]), 0)

    def test_available_excludes_busy_and_unusable(self):
        response = self.client.get(
            "/props/available/?date=2030-05-01"
        )
        names = [prop.name for prop in response.context["props"]]
        # Кубок занят активной бронью, Трон утерян:
        # свободны Шпага и Плащ.
        self.assertEqual(names, ["Плащ", "Шпага"])

    def test_available_cancelled_not_blocking(self):
        response = self.client.get(
            "/props/available/?date=2030-05-02"
        )
        names = [prop.name for prop in response.context["props"]]
        self.assertIn("Кубок", names)

    def test_available_invalid_date(self):
        response = self.client.get(
            "/props/available/?date=не-дата"
        )
        self.assertContains(response, "Укажите корректную дату.")
        self.assertEqual(len(response.context["props"]), 0)

    def test_movements_show_related_objects(self):
        response = self.client.get("/props/movements/")
        self.assertContains(response, "Всего записей: 1")
        self.assertContains(response, "выдача")
        self.assertContains(response, "Кубок")
        self.assertContains(response, "Склад №1")
        self.assertContains(response, "Иванов И. И.")
        self.assertContains(response, "04.10.2026 09:30")


class ReservationsPageTests(OrmDataMixin, TestCase):
    """Страницы приложения reservations на ORM."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.extra_reservation = Reservation.objects.create(
            prop=cls.repair_prop,
            production=cls.other_production,
            user=cls.user,
            reservation_date=datetime.date(2030, 6, 1),
            reserved_at=datetime.datetime(2026, 9, 21, 10, 0, 0),
        )

    def setUp(self):
        """Страницы броней открыты авторизованному (ПР14)."""
        self.client.force_login(self.user)

    def list_names(self, response):
        """Имена предметов со страницы списка броней."""
        return [
            row["prop_name"]
            for row in response.context["reservations"].object_list
        ]

    def test_reservations_list_active_only(self):
        response = self.client.get("/reservations/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.list_names(response),
            ["Кубок", "Плащ"],
        )
        self.assertContains(response, "01.05.2030")
        self.assertNotContains(response, "02.05.2030")

    def test_reservations_filter_by_prop(self):
        response = self.client.get(
            f"/reservations/?prop={self.prop.pk}"
        )
        self.assertEqual(self.list_names(response), ["Кубок"])

    def test_reservations_filter_by_production(self):
        response = self.client.get(
            f"/reservations/?production={self.other_production.pk}"
        )
        self.assertEqual(self.list_names(response), ["Плащ"])

    def test_reservations_filter_by_date(self):
        response = self.client.get(
            "/reservations/?date=2030-05-01"
        )
        self.assertEqual(self.list_names(response), ["Кубок"])

    def test_reservations_combined_filters(self):
        response = self.client.get(
            f"/reservations/?prop={self.prop.pk}"
            "&date=2030-05-01"
        )
        self.assertEqual(self.list_names(response), ["Кубок"])

    def test_reservations_filter_no_results(self):
        response = self.client.get(
            "/reservations/?date=2030-01-01"
        )
        self.assertContains(response, "Активных бронирований нет.")
        self.assertEqual(len(self.list_names(response)), 0)

    def test_reservations_invalid_date(self):
        """Некорректная дата перехватывается формой фильтрации."""
        response = self.client.get("/reservations/?date=мусор")
        self.assertEqual(response.status_code, 200)
        # Ошибка поля даты выводится под полем формы.
        self.assertContains(response, "Введите правильную дату.")
        # Страница продолжает работать: список показывается
        # без фильтрации по непроверенному значению.
        self.assertEqual(
            self.list_names(response),
            ["Кубок", "Плащ"],
        )

    def test_reservations_sort_by_prop(self):
        response = self.client.get("/reservations/?sort=prop")
        self.assertEqual(
            self.list_names(response),
            sorted(self.list_names(response)),
        )
        self.assertEqual(
            self.list_names(response),
            ["Кубок", "Плащ"],
        )

    def test_reservations_sort_by_production(self):
        response = self.client.get("/reservations/?sort=production")
        rows = list(
            response.context["reservations"].object_list
        )
        titles = [row["production_title"] for row in rows]
        self.assertEqual(titles, ["Вишнёвый сад", "Гроза"])

    def test_reservation_detail(self):
        response = self.client.get(
            f"/reservations/{self.reservation.pk}/"
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            f"Бронирование №{self.reservation.pk}",
        )
        self.assertContains(response, "Кубок")
        self.assertContains(response, "Гроза")
        self.assertContains(response, "Иванов И. И.")

    def test_reservation_detail_cancelled(self):
        response = self.client.get(
            f"/reservations/{self.cancelled.pk}/"
        )
        self.assertContains(response, "отменена")

    def test_reservation_detail_not_found(self):
        response = self.client.get("/reservations/999/")
        self.assertEqual(response.status_code, 404)

    def test_statistics(self):
        response = self.client.get("/reservations/statistics/")
        self.assertEqual(response.status_code, 200)
        stats = response.context["stats"]
        # Всего 3 брони: 2 активные, 1 отменённая, 0 завершённых.
        self.assertEqual(stats["total_reservations"], 3)
        self.assertEqual(stats["active_reservations"], 2)
        self.assertEqual(stats["cancelled_reservations"], 1)
        self.assertEqual(stats["completed_reservations"], 0)
        counts = {
            item["prop_name"]: item["reservations_count"]
            for item in response.context["statistics"]
        }
        self.assertEqual(counts["Кубок"], 1)
        self.assertEqual(counts["Плащ"], 1)
        self.assertEqual(counts["Шпага"], 0)
        self.assertEqual(counts["Трон"], 0)


class PaginationTests(OrmDataMixin, TestCase):
    """Пагинация списка бронирований (5 на страницу)."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        # Активные брони предмета Плащ: 7 созданных здесь
        # записей -> две страницы по 5 и 2 брони.
        for day in range(10, 17):
            Reservation.objects.create(
                prop=cls.repair_prop,
                production=cls.production,
                user=cls.user,
                reservation_date=datetime.date(2030, 7, day),
                reserved_at=datetime.datetime(2026, 9, 22, 10, 0, 0),
            )

    def setUp(self):
        """Страницы броней открыты авторизованному (ПР14)."""
        self.client.force_login(self.user)

    def test_two_pages_for_seven_items(self):
        response = self.client.get("/reservations/")
        page_obj = response.context["page_obj"]
        self.assertEqual(page_obj.paginator.num_pages, 2)
        self.assertEqual(len(response.context["reservations"]), 5)

    def test_second_page(self):
        response = self.client.get("/reservations/?page=2")
        page_obj = response.context["page_obj"]
        self.assertEqual(page_obj.number, 2)
        # Всего активных броней 8: на первой странице 5,
        # на второй — 3.
        self.assertEqual(len(response.context["reservations"]), 3)

    def test_invalid_page_falls_back_to_first(self):
        response = self.client.get("/reservations/?page=abc")
        self.assertEqual(response.context["page_obj"].number, 1)

    def test_page_out_of_range_falls_back_to_last(self):
        response = self.client.get("/reservations/?page=99")
        self.assertEqual(response.context["page_obj"].number, 2)

    def test_pagination_keeps_filters(self):
        response = self.client.get(
            f"/reservations/?prop={self.repair_prop.pk}"
            "&sort=prop&page=2"
        )
        page_obj = response.context["page_obj"]
        self.assertEqual(page_obj.number, 2)
        # Отфильтрованный список: 7 активных броней Плаща.
        self.assertEqual(page_obj.paginator.count, 7)
        content = response.content.decode("utf-8")
        # Ссылки навигации сохраняют фильтр и сортировку.
        self.assertIn(f"prop={self.repair_prop.pk}", content)
        self.assertIn("sort=prop", content)


class ContextProcessorTests(TestCase):
    """Контекстный процессор передаёт общие данные в шаблоны.

    site_name и props_count доступны на любой странице,
    наследующей base.html, без изменения представлений.
    """

    def test_site_name_and_props_count_available(self):
        response = self.client.get("/props/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["site_name"],
            "TheaterProps",
        )
        self.assertEqual(
            response.context["props_count"],
            Prop.objects.count(),
        )
        # Счётчик отображается в навигации базового шаблона.
        self.assertContains(
            response,
            f"Реквизит ({Prop.objects.count()})",
        )
