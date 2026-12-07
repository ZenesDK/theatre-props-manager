"""Тесты профиля пользователя (ПР14).

Профиль - UpdateView с LoginRequiredMixin, get_object()
возвращает request.user. Проверяются: перенаправление
гостя на вход, отображение логина (только чтение) и полей
формы, сохранение имени и почты, неизменность логина,
обращение только к собственным данным (у представления
нет идентификатора пользователя в URL).
"""

from django.contrib.auth import get_user_model
from django.test import TestCase

User = get_user_model()


class ProfileTests(TestCase):
    """Страница профиля и редактирование своих данных."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="rekvizitor",
            password="Parol-2026-kremlin",
            name="Анна Реквизитор",
            email="rekvizitor@example.com",
        )
        cls.other_user = User.objects.create_user(
            username="kollegа",
            password="Parol-2026-kremlin",
            name="Ольга Коллега",
            email="olga@example.com",
        )

    def test_profile_requires_login(self):
        """Гость перенаправляется на страницу входа."""
        response = self.client.get("/users/profile/")
        self.assertRedirects(
            response,
            "/users/login/?next=/users/profile/",
            fetch_redirect_response=False,
        )

    def test_profile_shows_readonly_username_and_form(self):
        """Профиль показывает логин readonly и поля формы."""
        self.client.force_login(self.user)
        response = self.client.get("/users/profile/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Мой профиль")
        # Логин выводится в поле readonly.
        self.assertContains(
            response,
            'value="rekvizitor"',
        )
        self.assertContains(response, "readonly")
        # Имя и почта заполнены значениями учётной записи.
        self.assertContains(response, 'value="Анна Реквизитор"')
        self.assertContains(
            response,
            'value="rekvizitor@example.com"',
        )
        # Логин в редактируемые поля формы не входит: второй
        # раз имя реквизитора встречается только в readonly.
        self.assertNotContains(response, 'name="username"')

    def test_profile_saves_name_and_email(self):
        """Изменённые имя и почта сохраняются в модели."""
        self.client.force_login(self.user)
        response = self.client.post(
            "/users/profile/",
            {
                "name": "Анна Реквизитор-Смирнова",
                "email": "anna.smirnova@example.com",
            },
        )
        self.assertRedirects(
            response,
            "/users/profile/",
            fetch_redirect_response=False,
        )
        self.user.refresh_from_db()
        self.assertEqual(
            self.user.name,
            "Анна Реквизитор-Смирнова",
        )
        self.assertEqual(
            self.user.email,
            "anna.smirnova@example.com",
        )

    def test_profile_cannot_change_username(self):
        """Логин не изменяется через страницу профиля."""
        self.client.force_login(self.user)
        response = self.client.post(
            "/users/profile/",
            {
                "username": "hacker",
                "name": "Анна Реквизитор",
                "email": "rekvizitor@example.com",
            },
        )
        self.assertRedirects(
            response,
            "/users/profile/",
            fetch_redirect_response=False,
        )
        self.user.refresh_from_db()
        # Логин остался прежним: поле не входит в форму.
        self.assertEqual(self.user.username, "rekvizitor")
        self.assertFalse(
            User.objects.filter(username="hacker").exists(),
        )

    def test_profile_edits_only_own_data(self):
        """Представление работает только с request.user.

        Второй пользователь существует в базе, но у страницы
        профиля нет идентификатора в URL: get_object() всегда
        возвращает текущего пользователя, изменить данные
        другого нельзя даже подстановкой адреса.
        """
        self.client.force_login(self.user)
        self.client.post(
            "/users/profile/",
            {
                "name": "Изменённое имя",
                "email": "olga@example.com",
            },
        )
        self.other_user.refresh_from_db()
        # Данные другого пользователя не тронуты.
        self.assertEqual(
            self.other_user.name,
            "Ольга Коллега",
        )

    def test_navigation_links_to_profile(self):
        """Навигация содержит ссылку «Мой профиль»."""
        self.client.force_login(self.user)
        response = self.client.get("/")
        self.assertContains(response, "Мой профиль")

    def test_profile_invalid_email_rejected(self):
        """Некорректная почта отклоняется ModelForm."""
        self.client.force_login(self.user)
        response = self.client.post(
            "/users/profile/",
            {
                "name": "Анна Реквизитор",
                "email": "не-почта",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Введите правильный адрес электронной почты.",
        )
        self.user.refresh_from_db()
        self.assertEqual(
            self.user.email,
            "rekvizitor@example.com",
        )
