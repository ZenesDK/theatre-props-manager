"""Тесты смены и восстановления пароля (ПР14).

Смена пароля (PasswordChangeView) проверяется авторизованным
пользователем: неверный текущий пароль отклоняется, корректный
меняет пароль и завершает другие сеансы. Восстановление
(PasswordResetView и связанные представления) проверяется
письмом: в тестах используется почтовый бэкенд locmem, чтобы
письмо не сохранялось в каталог sent_emails, а попадало в
memory - из него извлекается ссылка с uidb64 и token.
"""

import re

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings

User = get_user_model()

PASSWORD = "Parol-2026-kremlin"
NEW_PASSWORD = "Novyi-parol-2027-spasskaya"


class PasswordChangeTests(TestCase):
    """Смена пароля авторизованным пользователем."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="rekvizitor",
            password=PASSWORD,
            name="Анна Реквизитор",
            email="rekvizitor@example.com",
        )

    def setUp(self):
        self.client.force_login(self.user)

    def test_change_page_requires_authentication(self):
        """Гость перенаправляется на страницу входа."""
        self.client.logout()
        response = self.client.get("/users/password-change/")
        self.assertRedirects(
            response,
            "/users/login/?next=/users/password-change/",
            fetch_redirect_response=False,
        )

    def test_change_page_shows_three_fields(self):
        """Форма смены пароля содержит три поля."""
        response = self.client.get("/users/password-change/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Старый пароль")
        self.assertContains(response, "Новый пароль")
        self.assertContains(
            response,
            "Подтверждение нового пароля",
        )

    def test_wrong_old_password_rejected(self):
        """Неверный текущий пароль отклоняется формой."""
        response = self.client.post(
            "/users/password-change/",
            {
                "old_password": "ne-to-parol",
                "new_password1": NEW_PASSWORD,
                "new_password2": NEW_PASSWORD,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Ваш старый пароль введен неправильно.",
        )
        # Пароль не изменился: прежние учётные данные работают.
        self.client.logout()
        self.assertTrue(
            self.client.login(
                username="rekvizitor",
                password=PASSWORD,
            ),
        )

    def test_successful_password_change(self):
        """Корректная смена пароля и повторный вход с новым."""
        response = self.client.post(
            "/users/password-change/",
            {
                "old_password": PASSWORD,
                "new_password1": NEW_PASSWORD,
                "new_password2": NEW_PASSWORD,
            },
        )
        self.assertRedirects(
            response,
            "/users/password-change/done/",
            fetch_redirect_response=False,
        )
        # Прежний пароль больше не принимается.
        self.client.logout()
        self.assertFalse(
            self.client.login(
                username="rekvizitor",
                password=PASSWORD,
            ),
        )
        self.assertTrue(
            self.client.login(
                username="rekvizitor",
                password=NEW_PASSWORD,
            ),
        )

    def test_change_done_page(self):
        """Страница подтверждения смены пароля открывается."""
        self.client.get("/users/password-change/")
        response = self.client.get("/users/password-change/done/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Пароль успешно изменён")

    def test_navigation_has_change_link(self):
        """Навигация авторизованного содержит «Сменить пароль»."""
        response = self.client.get("/")
        self.assertContains(response, "Сменить пароль")


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
class PasswordResetTests(TestCase):
    """Восстановление забытого пароля по письму."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="statist",
            password=PASSWORD,
            name="Павел Статист",
            email="statist@example.com",
        )

    def test_reset_page_shown(self):
        """Страница запроса восстановления открывается."""
        response = self.client.get("/users/password-reset/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Восстановление пароля")
        # Со страницы входа доступна ссылка «Забыли пароль?».
        login_page = self.client.get("/users/login/")
        self.assertContains(login_page, "Забыли пароль?")

    def test_reset_done_page(self):
        """После запроса открывается страница «Проверьте почту»."""
        self.client.post(
            "/users/password-reset/",
            {"email": "statist@example.com"},
        )
        response = self.client.get("/users/password-reset/done/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Проверьте почту")

    def test_reset_sends_letter_with_link(self):
        """Письмо восстановления содержит ссылку с uid и token."""
        response = self.client.post(
            "/users/password-reset/",
            {"email": "statist@example.com"},
        )
        self.assertRedirects(
            response,
            "/users/password-reset/done/",
            fetch_redirect_response=False,
        )
        # Письмо сформировано бэкендом locmem.
        self.assertEqual(len(mail.outbox), 1)
        letter = mail.outbox[0]
        self.assertEqual(
            letter.subject,
            "Восстановление пароля TheaterProps",
        )
        self.assertEqual(
            letter.from_email,
            "theaterprops@example.com",
        )
        self.assertIn("statist@example.com", letter.to)
        # Ссылка содержит закодированный идентификатор
        # пользователя и токен подтверждения.
        match = re.search(
            r"http://testserver/users/password-reset/"
            r"([\w-]+)/([\w-]+)/",
            letter.body,
        )
        self.assertIsNotNone(match)

    def test_reset_unknown_email_is_silent(self):
        """Для неизвестного адреса письмо не формируется.

        Страница подтверждения показывается та же: Django не
        раскрывает, есть ли учётная запись с таким адресом.
        """
        response = self.client.post(
            "/users/password-reset/",
            {"email": "nobody@example.com"},
        )
        self.assertRedirects(
            response,
            "/users/password-reset/done/",
            fetch_redirect_response=False,
        )
        self.assertEqual(len(mail.outbox), 0)

    def test_full_reset_flow_changes_password(self):
        """Полный сценарий: письмо, ссылка, новый пароль, вход."""
        self.client.post(
            "/users/password-reset/",
            {"email": "statist@example.com"},
        )
        letter = mail.outbox[0]
        match = re.search(
            r"http://testserver/users/password-reset/"
            r"([\w-]+)/([\w-]+)/",
            letter.body,
        )
        confirm_url = (
            f"/users/password-reset/{match.group(1)}/"
            f"{match.group(2)}/"
        )
        # GET по действующей ссылке перенаправляет на адрес
        # ".../set-password/": токен сохраняется в сессии и не
        # попадает в Referer заголовок (защита ПР14).
        response = self.client.get(confirm_url)
        self.assertEqual(response.status_code, 302)
        set_password_url = response["Location"]
        self.assertTrue(set_password_url.endswith("set-password/"))

        response = self.client.get(set_password_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Установка нового пароля")

        response = self.client.post(
            set_password_url,
            {
                "new_password1": NEW_PASSWORD,
                "new_password2": NEW_PASSWORD,
            },
        )
        self.assertRedirects(
            response,
            "/users/password-reset/complete/",
            fetch_redirect_response=False,
        )
        # Вход выполняется с новым паролем, старый отклонён.
        self.assertFalse(
            self.client.login(
                username="statist",
                password=PASSWORD,
            ),
        )
        self.assertTrue(
            self.client.login(
                username="statist",
                password=NEW_PASSWORD,
            ),
        )

    def test_broken_token_link_rejected(self):
        """Ссылка с повреждённым токеном не открывает форму."""
        self.client.post(
            "/users/password-reset/",
            {"email": "statist@example.com"},
        )
        letter = mail.outbox[0]
        match = re.search(
            r"http://testserver/users/password-reset/"
            r"([\w-]+)/([\w-]+)/",
            letter.body,
        )
        response = self.client.get(
            f"/users/password-reset/{match.group(1)}/"
            f"broken-token-x/",
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Ссылка для восстановления пароля недействительна",
        )
