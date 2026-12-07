"""Тесты аутентификации пользователей (ПР14).

Проверяют страницы входа и выхода на встроенных
представлениях LoginView и LogoutView: отображение формы,
ошибку при некорректных учётных данных, создание и
завершение пользовательской сессии, перенаправления по
настройкам LOGIN_URL / LOGIN_REDIRECT_URL /
LOGOUT_REDIRECT_URL и отображение состояния авторизации
в общей навигации.
"""

import datetime

from django.contrib.auth import get_user_model
from django.test import TestCase

from props.models import Location, Prop

User = get_user_model()


class LoginTests(TestCase):
    """Страница входа и аутентификация пользователя."""

    @classmethod
    def setUpTestData(cls):
        cls.location = Location.objects.create(name="Склад №1")
        cls.prop = Prop.objects.create(
            inventory_number="ТР-101",
            name="Тестовый реквизит",
            category="бутафория",
            condition="хорошее",
            status=Prop.STATUS_STOCK,
            location=cls.location,
            created_at=datetime.datetime(2026, 11, 10, 9, 0, 0),
        )
        cls.user = User.objects.create_user(
            username="rekvizitor",
            password="Parol-2026-kremlin",
            name="Анна Реквизитор",
            email="rekvizitor@example.com",
        )

    def test_login_page_uses_auth_form(self):
        """Страница входа открывается и содержит форму."""
        response = self.client.get("/users/login/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Вход в TheaterProps")
        self.assertContains(response, "Имя пользователя")
        self.assertContains(response, "Пароль")
        self.assertContains(response, "csrfmiddlewaretoken")
        # Скрытое поле next для возврата на исходную страницу.
        self.assertContains(response, 'name="next"')

    def test_login_page_shown_to_guest_in_navigation(self):
        """Гость видит ссылку «Войти», а не имя пользователя."""
        response = self.client.get("/")
        self.assertContains(response, "Войти")
        self.assertNotContains(response, "Анна Реквизитор")
        self.assertNotContains(response, "Выйти")

    def test_login_wrong_password_shows_error(self):
        """Некорректные учётные данные возвращают ошибку."""
        response = self.client.post(
            "/users/login/",
            {
                "username": "rekvizitor",
                "password": "wrong-password",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Неверное имя пользователя или пароль.",
        )
        # Сессия не создана: пользователь остался гостем.
        self.assertFalse(
            response.wsgi_request.user.is_authenticated
        )

    def test_login_unknown_user_shows_error(self):
        """Несуществующий пользователь не проходит вход."""
        response = self.client.post(
            "/users/login/",
            {
                "username": "nobody",
                "password": "Parol-2026-kremlin",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Неверное имя пользователя или пароль.",
        )

    def test_login_success_redirects_to_index(self):
        """Успешный вход перенаправляет на главную страницу."""
        response = self.client.post(
            "/users/login/",
            {
                "username": "rekvizitor",
                "password": "Parol-2026-kremlin",
            },
        )
        self.assertRedirects(response, "/", fetch_redirect_response=False)
        self.assertTrue(
            response.wsgi_request.user.is_authenticated
        )

    def test_login_respects_next_parameter(self):
        """Вход возвращает пользователя на адрес из next."""
        response = self.client.post(
            "/users/login/?next=/props/",
            {
                "username": "rekvizitor",
                "password": "Parol-2026-kremlin",
            },
        )
        self.assertRedirects(
            response,
            "/props/",
            fetch_redirect_response=False,
        )

    def test_authenticated_navigation_shows_user_name(self):
        """После входа навигация показывает имя и кнопку выхода."""
        self.client.force_login(self.user)
        response = self.client.get("/")
        self.assertContains(response, "Анна Реквизитор")
        self.assertContains(response, "Выйти")
        self.assertNotContains(response, ">Войти<")


class LogoutTests(TestCase):
    """Завершение пользовательского сеанса."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="statist",
            password="Parol-2026-kremlin",
            name="Павел Статист",
        )

    def test_logout_requires_post(self):
        """LogoutView в Django 5.2 работает только по POST."""
        response = self.client.get("/users/logout/")
        self.assertEqual(response.status_code, 405)

    def test_logout_post_ends_session(self):
        """POST-запрос завершает сеанс и возвращает на главную."""
        self.client.force_login(self.user)
        response = self.client.post("/users/logout/")
        self.assertRedirects(
            response,
            "/",
            fetch_redirect_response=False,
        )
        # После выхода пользователь - гость.
        self.assertFalse(
            response.wsgi_request.user.is_authenticated
        )

    def test_navigation_after_logout(self):
        """После выхода навигация снова показывает «Войти»."""
        self.client.force_login(self.user)
        self.client.post("/users/logout/")
        response = self.client.get("/")
        self.assertContains(response, "Войти")
        self.assertNotContains(response, "Павел Статист")
