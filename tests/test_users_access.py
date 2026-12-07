"""Тесты разграничения доступа к броням (ПР14).

Проверяют сценарии итоговой проверки подраздела 5.1.9
методички: перенаправление гостя на вход, ограничение
списка собственными бронями, недоступность чужих записей
по прямым адресам (404 вместо 200), серверное назначение
владельца при создании, отмену только собственных броней
и сохранение доступности статистики и предметов.
"""

import datetime

from django.contrib.auth import get_user_model
from django.test import TestCase

from props.models import Location, Prop
from reservations.models import Production, Reservation

User = get_user_model()

LOGIN_URL = "/users/login/"


def make_user(username: str, name: str) -> User:
    """Создать учётную запись с типовым паролем."""
    return User.objects.create_user(
        username=username,
        password="Parol-2026-kremlin",
        name=name,
        email=f"{username}@example.com",
    )


class AccessControlDataMixin:
    """Данные для проверки доступа: два пользователя и брони.

    Пользователь А (user_a) - две активные брони и одна
    отменённая; пользователь Б (user_b) - одна активная.
    Идентификаторы не фиксируются: в тестах используются
    первичные ключи объектов.
    """

    @classmethod
    def setUpTestData(cls):
        cls.user_a = make_user("user-a", "Пользователь А")
        cls.user_b = make_user("user-b", "Пользователь Б")
        cls.location = Location.objects.create(name="Склад №1")
        cls.production = Production.objects.create(title="Гроза")
        cls.prop = Prop.objects.create(
            inventory_number="ТР-201",
            name="Кубок",
            category="бутафория",
            condition="хорошее",
            status=Prop.STATUS_STOCK,
            location=cls.location,
            created_at=datetime.datetime(2026, 11, 1, 9, 0, 0),
        )
        cls.other_prop = Prop.objects.create(
            inventory_number="ТР-202",
            name="Шпага",
            category="оружие",
            condition="новое",
            status=Prop.STATUS_STOCK,
            location=cls.location,
            created_at=datetime.datetime(2026, 11, 1, 9, 0, 0),
        )
        cls.res_a1 = Reservation.objects.create(
            prop=cls.prop,
            production=cls.production,
            user=cls.user_a,
            reservation_date=datetime.date(2031, 3, 1),
            reserved_at=datetime.datetime(2026, 12, 1, 10, 0, 0),
        )
        cls.res_a2 = Reservation.objects.create(
            prop=cls.other_prop,
            production=cls.production,
            user=cls.user_a,
            reservation_date=datetime.date(2031, 3, 2),
            reserved_at=datetime.datetime(2026, 12, 1, 10, 5, 0),
        )
        cls.res_a_cancelled = Reservation.objects.create(
            prop=cls.prop,
            production=cls.production,
            user=cls.user_a,
            reservation_date=datetime.date(2031, 3, 3),
            reserved_at=datetime.datetime(2026, 12, 1, 10, 10, 0),
            status=Reservation.Status.CANCELLED,
        )
        cls.res_b1 = Reservation.objects.create(
            prop=cls.other_prop,
            production=cls.production,
            user=cls.user_b,
            reservation_date=datetime.date(2031, 3, 4),
            reserved_at=datetime.datetime(2026, 12, 1, 11, 0, 0),
        )


class AnonymousAccessTests(AccessControlDataMixin, TestCase):
    """Гость перенаправляется на страницу входа."""

    def test_anonymous_list_redirects_to_login(self):
        response = self.client.get("/reservations/")
        self.assertRedirects(
            response,
            f"{LOGIN_URL}?next=/reservations/",
            fetch_redirect_response=False,
        )

    def test_anonymous_detail_redirects_to_login(self):
        response = self.client.get(f"/reservations/{self.res_a1.pk}/")
        self.assertRedirects(
            response,
            f"{LOGIN_URL}?next=/reservations/{self.res_a1.pk}/",
            fetch_redirect_response=False,
        )

    def test_anonymous_create_redirects_to_login(self):
        response = self.client.get("/reservations/create/")
        self.assertRedirects(
            response,
            f"{LOGIN_URL}?next=/reservations/create/",
            fetch_redirect_response=False,
        )

    def test_anonymous_update_redirects_to_login(self):
        url = f"/reservations/{self.res_a1.pk}/edit/"
        response = self.client.get(url)
        self.assertRedirects(
            response,
            f"{LOGIN_URL}?next={url}",
            fetch_redirect_response=False,
        )

    def test_anonymous_cancel_post_redirects_to_login(self):
        """POST-отмена гостем: сначала вход, статус не меняется."""
        response = self.client.post(
            f"/reservations/{self.res_a1.pk}/cancel/",
        )
        self.assertRedirects(
            response,
            f"{LOGIN_URL}?next=/reservations/"
            f"{self.res_a1.pk}/cancel/",
            fetch_redirect_response=False,
        )
        self.res_a1.refresh_from_db()
        self.assertEqual(
            self.res_a1.status,
            Reservation.Status.ACTIVE,
        )

    def test_anonymous_cancel_get_returns_405(self):
        """Прямой GET-запрос отмены отклоняется require_POST.

        login_required стоит внешним декоратором, поэтому
        авторизованный гость получает 405 от require_POST,
        а неавторизованный был бы перенаправлен на вход.
        """
        self.client.force_login(self.user_a)
        response = self.client.get(
            f"/reservations/{self.res_a1.pk}/cancel/",
        )
        self.assertEqual(response.status_code, 405)

    def test_public_pages_stay_accessible(self):
        """Главная, предметы, журнал и статистика открыты всем."""
        for url in (
            "/",
            "/props/",
            "/props/available/",
            "/props/movements/",
            "/reservations/statistics/",
        ):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)


class OwnerAccessTests(AccessControlDataMixin, TestCase):
    """Пользователь А видит и изменяет только свои брони."""

    def setUp(self):
        self.client.force_login(self.user_a)

    def test_list_shows_only_own_active_reservations(self):
        """В списке две активные брони А; брони Б и отменённые нет."""
        response = self.client.get("/reservations/")
        self.assertEqual(response.status_code, 200)
        rows = response.context["reservations"].object_list
        self.assertEqual(len(rows), 2)
        dates = {row["reservation_date"] for row in rows}
        self.assertEqual(
            dates,
            {datetime.date(2031, 3, 1), datetime.date(2031, 3, 2)},
        )
        content = response.content.decode("utf-8")
        # Активная бронь Б и отменённая бронь А не выводятся.
        self.assertNotIn("04.03.2031", content)
        self.assertNotIn("03.03.2031", content)

    def test_own_detail_is_available(self):
        response = self.client.get(f"/reservations/{self.res_a1.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            f"Бронирование №{self.res_a1.pk}",
        )

    def test_own_cancelled_detail_is_available(self):
        """Карточка собственной отменённой брони открывается."""
        response = self.client.get(
            f"/reservations/{self.res_a_cancelled.pk}/",
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "отменена")

    def test_other_user_detail_gives_404(self):
        """Чужая бронь по прямой ссылке не найдётся в наборе."""
        response = self.client.get(f"/reservations/{self.res_b1.pk}/")
        self.assertEqual(response.status_code, 404)

    def test_other_user_edit_gives_404(self):
        response = self.client.get(
            f"/reservations/{self.res_b1.pk}/edit/",
        )
        self.assertEqual(response.status_code, 404)

    def test_other_user_cancel_post_gives_404(self):
        """POST-отмена чужой брони: 404, статус не изменился."""
        response = self.client.post(
            f"/reservations/{self.res_b1.pk}/cancel/",
        )
        self.assertEqual(response.status_code, 404)
        self.res_b1.refresh_from_db()
        self.assertEqual(
            self.res_b1.status,
            Reservation.Status.ACTIVE,
        )

    def test_own_cancel_changes_status(self):
        """Собственная активная бронь отменяется сменой статуса."""
        response = self.client.post(
            f"/reservations/{self.res_a1.pk}/cancel/",
        )
        self.assertRedirects(
            response,
            "/reservations/",
            fetch_redirect_response=False,
        )
        self.res_a1.refresh_from_db()
        self.assertEqual(
            self.res_a1.status,
            Reservation.Status.CANCELLED,
        )

    def test_missing_reservation_gives_404(self):
        response = self.client.get("/reservations/999/")
        self.assertEqual(response.status_code, 404)


class CreateOwnershipTests(AccessControlDataMixin, TestCase):
    """Владелец новой брони назначается на стороне сервера."""

    def setUp(self):
        self.client.force_login(self.user_a)

    def test_created_reservation_gets_current_user(self):
        """Владелец брони - авторизованный пользователь А."""
        response = self.client.post(
            "/reservations/create/",
            {
                "prop": self.other_prop.pk,
                "production": self.production.pk,
                "reservation_date": "2031-04-10",
            },
        )
        self.assertRedirects(
            response,
            "/reservations/",
            fetch_redirect_response=False,
        )
        created = Reservation.objects.get(
            prop=self.other_prop,
            reservation_date=datetime.date(2031, 4, 10),
        )
        # Владелец назначен сервером, а не значением из формы.
        self.assertEqual(created.user, self.user_a)
        self.assertIsNotNone(created.reserved_at)
        self.assertEqual(
            created.status,
            Reservation.Status.ACTIVE,
        )

    def test_created_reservation_visible_to_owner_only(self):
        """Новая бронь А видна А и скрыта от Б."""
        self.client.post(
            "/reservations/create/",
            {
                "prop": self.other_prop.pk,
                "production": self.production.pk,
                "reservation_date": "2031-04-11",
            },
        )
        client_b = self.client
        client_b.force_login(self.user_b)
        response = client_b.get("/reservations/")
        rows = response.context["reservations"].object_list
        dates = {row["reservation_date"] for row in rows}
        self.assertNotIn(datetime.date(2031, 4, 11), dates)
