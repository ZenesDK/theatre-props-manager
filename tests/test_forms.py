"""Тесты форм Django (ПР11).

Проверяют форму фильтрации списка броней (GET-параметры,
сохранение значений, обработка некорректных данных),
создание и редактирование брони через ModelForm (правила
предметной области: прошедшая дата, занятость предмета,
годность к бронированию, служебное поле reserved_at),
отмену брони через POST-запрос и загрузку фото предмета.

Страницы броней (ПР14) открыты только авторизованному
пользователю: клиентские тесты выполняются после force_login(),
фикстурные брони принадлежат пользователю user.

Данные создаются моделями Django в тестовой базе
(OrmDataMixin из тестов ПР9-ПР10); тестовый клиент Django
не проверяет CSRF-токен, поэтому POST-запросы имитируют
штатную отправку формы из шаблона.
"""

import datetime
import io
import os
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone

from reservations.models import Reservation

from test_orm_pages import OrmDataMixin


def make_png(name: str = "photo.png") -> SimpleUploadedFile:
    """Вернуть маленький PNG-файл для загрузки в форму.

    Изображение создаётся библиотекой Pillow (2x2 пикселя):
    ImageField при проверке формы убеждается, что файл
    распознаётся как изображение.
    """
    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (2, 2), "red").save(buffer, format="PNG")
    return SimpleUploadedFile(
        name,
        buffer.getvalue(),
        content_type="image/png",
    )


class ReservationFilterFormTests(OrmDataMixin, TestCase):
    """Форма фильтрации списка броней (GET-запросы)."""

    def setUp(self):
        """Страницы броней открыты авторизованному (ПР14)."""
        self.client.force_login(self.user)

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        # Вторая активная бронь (предмет Плащ): как в данных
        # тестов страниц — список активных броней не пустой.
        cls.extra = Reservation.objects.create(
            prop=cls.repair_prop,
            production=cls.other_production,
            user=cls.user,
            reservation_date=datetime.date(2030, 6, 1),
            reserved_at=datetime.datetime(2026, 9, 21, 10, 0, 0),
        )

    def test_filter_form_rendered_unbound(self):
        """Без GET-параметров форма несвязанная, список полный."""
        response = self.client.get("/reservations/")
        self.assertEqual(response.status_code, 200)
        form = response.context["form"]
        self.assertFalse(form.is_bound)
        # Поля формы с подписями отображаются на странице.
        self.assertContains(response, "Дата")
        self.assertContains(response, "Предмет")
        self.assertContains(response, "Постановка")
        self.assertContains(response, "Сортировка")
        # Варианты предметов формирует ModelChoiceField.
        self.assertContains(response, "Все предметы")
        self.assertContains(response, "Кубок")

    def test_filter_form_keeps_selected_values(self):
        """Выбранные значения сохраняются после отправки."""
        response = self.client.get(
            f"/reservations/?date=2030-05-01&prop={self.prop.pk}"
        )
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        # Поле даты заполнено переданным значением.
        self.assertIn('value="2030-05-01"', content)
        # Предмет выбран в списке.
        self.assertIn(f'value="{self.prop.pk}" selected', content)

    def test_filter_invalid_date_shows_field_error(self):
        """Мусорная дата: ошибка поля, страница не падает."""
        response = self.client.get("/reservations/?date=мусор")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Введите правильную дату.")
        self.assertContains(
            response,
            "Проверьте введённые значения фильтров.",
        )
        # Фильтрация по непроверенному значению не выполнялась.
        self.assertEqual(
            len(response.context["reservations"].object_list), 2
        )

    def test_filter_unknown_prop_shows_error(self):
        """Несуществующий предмет отклоняется ModelChoiceField."""
        response = self.client.get("/reservations/?prop=999999")
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Проверьте введённые значения фильтров.",
        )
        # Список остаётся полным, приложение работает.
        self.assertEqual(
            len(response.context["reservations"].object_list), 2
        )

    def test_filter_unknown_sort_shows_error(self):
        """Неизвестная сортировка не проходит валидацию choices."""
        response = self.client.get("/reservations/?sort=мусор")
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Проверьте введённые значения фильтров.",
        )

    def test_filter_combined_params_still_work(self):
        """Корректные параметры фильтруют список как раньше."""
        response = self.client.get(
            f"/reservations/?prop={self.repair_prop.pk}"
            "&sort=prop"
        )
        names = [
            row["prop_name"]
            for row in response.context["reservations"].object_list
        ]
        self.assertEqual(names, ["Плащ"])


class ReservationCreateTests(OrmDataMixin, TestCase):
    """Создание брони через ModelForm (reservation_create)."""

    def setUp(self):
        """Страницы броней открыты авторизованному (ПР14)."""
        self.client.force_login(self.user)

    def test_create_page_shows_form_with_csrf(self):
        response = self.client.get("/reservations/create/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Новая бронь")
        # POST-форма обязана включать CSRF-токен.
        self.assertContains(response, "csrfmiddlewaretoken")
        # Статус не входит в форму: им управляет приложение.
        self.assertNotContains(response, "Статус бронирования")

    def test_create_page_has_today_initial_date(self):
        """Начальное значение даты — сегодняшняя дата."""
        response = self.client.get("/reservations/create/")
        content = response.content.decode("utf-8")
        self.assertIn(
            f'value="{timezone.now().date().isoformat()}"',
            content,
        )

    def test_create_valid_post_saves_active_reservation(self):
        """Корректные данные: запись создана со статусом ACTIVE."""
        response = self.client.post(
            "/reservations/create/",
            {
                "prop": self.issued_prop.pk,
                "production": self.production.pk,
                "reserved_by": self.employee.pk,
                "reservation_date": "2031-01-05",
            },
        )
        self.assertRedirects(response, "/reservations/")
        created = Reservation.objects.get(
            prop=self.issued_prop,
            reservation_date=datetime.date(2031, 1, 5),
        )
        self.assertEqual(created.status, Reservation.Status.ACTIVE)
        # Служебное поле времени оформления задано сервером.
        self.assertIsNotNone(created.reserved_at)
        # Новая бронь видна в списке активных: одна была
        # в данных миксина, вторая создана формой.
        self.assertEqual(Reservation.objects.active().count(), 2)

    def test_create_past_date_rejected(self):
        """Прошедшая дата отклоняется clean_reservation_date."""
        response = self.client.post(
            "/reservations/create/",
            {
                "prop": self.issued_prop.pk,
                "production": self.production.pk,
                "reservation_date": "2020-01-01",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Нельзя создать бронирование на прошедшую дату.",
        )
        # Некорректные данные не сохраняются.
        self.assertEqual(Reservation.objects.count(), 2)

    def test_create_conflict_with_active_reservation(self):
        """Повторная бронь занятого предмета на ту же дату."""
        response = self.client.post(
            "/reservations/create/",
            {
                "prop": self.prop.pk,
                "production": self.production.pk,
                "reservation_date": "2030-05-01",
            },
        )
        self.assertEqual(response.status_code, 200)
        # Общая ошибка формы (не привязана к полю).
        self.assertContains(
            response,
            "Выбранный предмет уже забронирован на эту дату.",
        )
        self.assertEqual(Reservation.objects.count(), 2)

    def test_create_allowed_when_only_cancelled(self):
        """Отменённая бронь не мешает создать новую на дату."""
        response = self.client.post(
            "/reservations/create/",
            {
                "prop": self.prop.pk,
                "production": self.other_production.pk,
                "reservation_date": "2030-05-02",
            },
        )
        self.assertRedirects(response, "/reservations/")
        self.assertEqual(
            Reservation.objects.filter(
                prop=self.prop,
                reservation_date=datetime.date(2030, 5, 2),
                status=Reservation.Status.ACTIVE,
            ).count(),
            1,
        )

    def test_create_lost_prop_rejected(self):
        """Утерянный предмет нельзя забронировать (bookable)."""
        response = self.client.post(
            "/reservations/create/",
            {
                "prop": self.lost_prop.pk,
                "production": self.production.pk,
                "reservation_date": "2031-01-05",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "он утерян или списан.")
        self.assertEqual(Reservation.objects.count(), 2)


class ReservationUpdateTests(OrmDataMixin, TestCase):
    """Редактирование активной брони через instance."""

    def setUp(self):
        """Страницы броней открыты авторизованному (ПР14)."""
        self.client.force_login(self.user)

    def test_update_page_prefilled_with_instance(self):
        response = self.client.get(
            f"/reservations/{self.reservation.pk}/edit/"
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            f"Редактирование брони №{self.reservation.pk}",
        )
        self.assertContains(response, "Сохранить изменения")
        form = response.context["form"]
        self.assertEqual(form.instance, self.reservation)

    def test_update_save_unchanged_historical_date(self):
        """Сохранение без изменений не считает бронь конфликтной.

        У записи дата из прошлого (исторические данные ПР7):
        при редактировании правило о прошедшей дате не действует,
        а проверка занятости исключает саму запись exclude(pk=).
        """
        response = self.client.post(
            f"/reservations/{self.reservation.pk}/edit/",
            {
                "prop": self.prop.pk,
                "production": self.production.pk,
                "reserved_by": self.employee.pk,
                "reservation_date": "2030-05-01",
            },
        )
        self.assertRedirects(response, "/reservations/")
        # Дубликат не создан: запись одна, дата не изменилась.
        self.assertEqual(Reservation.objects.count(), 2)
        self.reservation.refresh_from_db()
        self.assertEqual(
            self.reservation.reservation_date,
            datetime.date(2030, 5, 1),
        )

    def test_update_change_date_to_future(self):
        """Изменение даты сохраняется без создания новой записи."""
        response = self.client.post(
            f"/reservations/{self.reservation.pk}/edit/",
            {
                "prop": self.prop.pk,
                "production": self.production.pk,
                "reserved_by": self.employee.pk,
                "reservation_date": "2031-06-01",
            },
        )
        self.assertRedirects(response, "/reservations/")
        self.assertEqual(Reservation.objects.count(), 2)
        self.reservation.refresh_from_db()
        self.assertEqual(
            self.reservation.reservation_date,
            datetime.date(2031, 6, 1),
        )

    def test_update_conflict_with_other_active(self):
        """Конфликт с другой активной бронью отклоняется."""
        Reservation.objects.create(
            prop=self.repair_prop,
            production=self.production,
            reservation_date=datetime.date(2031, 6, 1),
            reserved_at=datetime.datetime(2026, 9, 21, 10, 0, 0),
        )
        response = self.client.post(
            f"/reservations/{self.reservation.pk}/edit/",
            {
                "prop": self.repair_prop.pk,
                "production": self.production.pk,
                "reservation_date": "2031-06-01",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Выбранный предмет уже забронирован на эту дату.",
        )
        self.assertEqual(Reservation.objects.count(), 3)

    def test_update_not_found(self):
        response = self.client.get("/reservations/999/edit/")
        self.assertEqual(response.status_code, 404)

    def test_update_cancelled_reservation_not_editable(self):
        """Отменённую бронь нельзя открыть для редактирования."""
        response = self.client.get(
            f"/reservations/{self.cancelled.pk}/edit/"
        )
        self.assertEqual(response.status_code, 404)


class ReservationCancelTests(OrmDataMixin, TestCase):
    """Отмена брони через POST-запрос."""

    def setUp(self):
        """Страницы броней открыты авторизованному (ПР14)."""
        self.client.force_login(self.user)

    def test_cancel_post_changes_status(self):
        response = self.client.post(
            f"/reservations/{self.reservation.pk}/cancel/",
        )
        self.assertRedirects(response, "/reservations/")
        self.reservation.refresh_from_db()
        self.assertEqual(
            self.reservation.status,
            Reservation.Status.CANCELLED,
        )
        # Запись сохранена в истории, а не удалена.
        self.assertEqual(Reservation.objects.count(), 2)
        # Отменённая бронь исчезла из списка активных:
        # активная бронь в данных миксина была одна.
        self.assertEqual(Reservation.objects.active().count(), 0)

    def test_cancel_get_not_allowed(self):
        """Прямой GET-запрос к отмене возвращает 405."""
        response = self.client.get(
            f"/reservations/{self.reservation.pk}/cancel/"
        )
        self.assertEqual(response.status_code, 405)
        self.reservation.refresh_from_db()
        self.assertEqual(
            self.reservation.status,
            Reservation.Status.ACTIVE,
        )

    def test_cancel_inactive_reservation_not_found(self):
        """Повторная отмена неактивной брони даёт 404."""
        response = self.client.post(
            f"/reservations/{self.cancelled.pk}/cancel/",
        )
        self.assertEqual(response.status_code, 404)


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class ReservationPhotoTests(OrmDataMixin, TestCase):
    """Загрузка и отображение фото предмета."""

    def test_photo_page_has_multipart_form(self):
        url = f"/props/{self.prop.slug}/photo/"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        content = response.content.decode("utf-8")
        # Форма передачи файла обязана использовать enctype.
        self.assertIn('enctype="multipart/form-data"', content)
        self.assertIn("csrfmiddlewaretoken", content)

    def test_photo_upload_saves_file_and_redirects(self):
        url = f"/props/{self.prop.slug}/photo/"
        response = self.client.post(
            url,
            {"photo": make_png("kubok.png")},
            format="multipart",
        )
        self.assertRedirects(
            response,
            f"/props/{self.prop.slug}/",
        )
        self.prop.refresh_from_db()
        self.assertTrue(self.prop.photo)
        self.assertIn("props/", self.prop.photo.name)
        # Файл реально сохранён в медиакаталоге MEDIA_ROOT.
        self.assertTrue(os.path.exists(self.prop.photo.path))

    def test_detail_page_shows_uploaded_photo(self):
        self.client.post(
            f"/props/{self.prop.slug}/photo/",
            {"photo": make_png()},
            format="multipart",
        )
        # Экземпляр из setUpTestData не видит загрузку
        # без перечитывания из базы.
        self.prop.refresh_from_db()
        response = self.client.get(f"/props/{self.prop.slug}/")
        self.assertContains(response, "img")
        self.assertContains(response, self.prop.photo.url)

    def test_detail_page_without_photo_shows_message(self):
        response = self.client.get(f"/props/{self.prop.slug}/")
        self.assertContains(response, "Фото не загружено.")

    def test_photo_replace_updates_record(self):
        """Повторная загрузка заменяет файл в записи."""
        url = f"/props/{self.prop.slug}/photo/"
        self.client.post(url, {"photo": make_png("a.png")},
                         format="multipart")
        self.client.post(url, {"photo": make_png("b.png")},
                         format="multipart")
        self.prop.refresh_from_db()
        self.assertTrue(self.prop.photo.name.endswith("b.png"))

    def test_upload_non_image_rejected(self):
        """ImageField отклоняет файл, не являющийся изображением."""
        bad_file = SimpleUploadedFile(
            "fake.txt",
            "это не изображение".encode("utf-8"),
            content_type="text/plain",
        )
        response = self.client.post(
            f"/props/{self.prop.slug}/photo/",
            {"photo": bad_file},
            format="multipart",
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Фото предмета")
        self.prop.refresh_from_db()
        self.assertFalse(self.prop.photo)
