"""Тесты регистрации пользователей (ПР14).

Регистрация реализована связкой CreateView +
CustomUserCreationForm (наследование от UserCreationForm).
Проверяются: отображение формы, успешное создание учётной
записи с хешированным паролем и переход на страницу
подтверждения, отклонение занятого логина, несовпадающих
паролей и некорректного адреса почты, обязательность почты,
возможность входа под созданной учётной записью.
"""

from django.contrib.auth import get_user_model
from django.test import TestCase

User = get_user_model()

PASSWORD = "Parol-2026-kremlin"

VALID_DATA = {
    "username": "artist",
    "name": "Мария Художница",
    "email": "artist@example.com",
    "password1": PASSWORD,
    "password2": PASSWORD,
}


class RegistrationTests(TestCase):
    """Страница регистрации и создание учётных записей."""

    def test_register_page_shows_form(self):
        """Страница регистрации открывается с формой."""
        response = self.client.get("/users/register/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Регистрация в TheaterProps")
        for label in (
            "Логин",
            "Имя для отображения",
            "Электронная почта",
            "Пароль",
        ):
            self.assertContains(response, label)
        self.assertContains(response, "csrfmiddlewaretoken")

    def test_login_page_links_to_register(self):
        """Со страницы входа доступна ссылка на регистрацию."""
        response = self.client.get("/users/login/")
        self.assertContains(response, "Зарегистрироваться")

    def test_successful_registration_redirects_to_done(self):
        """Успешная регистрация открывает страницу подтверждения."""
        response = self.client.post(
            "/users/register/",
            VALID_DATA,
        )
        self.assertRedirects(
            response,
            "/users/register-done/",
            fetch_redirect_response=False,
        )
        self.assertTrue(
            User.objects.filter(username="artist").exists(),
        )

    def test_registered_password_is_hashed(self):
        """Пароль сохраняется в хешированном виде."""
        self.client.post("/users/register/", VALID_DATA)
        user = User.objects.get(username="artist")
        self.assertFalse(user.check_password(PASSWORD[:8]))
        self.assertNotEqual(user.password, PASSWORD)
        # set_password() базовой формы сохранил корректный хеш.
        self.assertTrue(user.check_password(PASSWORD))
        # Пароль хеширован: в базе нет открытого текста.
        self.assertTrue(user.password.startswith("pbkdf2_"))

    def test_register_done_page_links_to_login(self):
        """Страница подтверждения ведёт ко входу."""
        response = self.client.get("/users/register-done/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Регистрация завершена")
        self.assertContains(response, "Перейти к входу")

    def test_can_login_after_registration(self):
        """Вход под учётной записью, созданной на сайте."""
        self.client.post("/users/register/", VALID_DATA)
        self.assertTrue(
            self.client.login(
                username="artist",
                password=PASSWORD,
            ),
        )
        response = self.client.get("/")
        self.assertContains(response, "Мария Художница")

    def test_duplicate_username_rejected(self):
        """Занятый логин отклоняется проверкой уникальности."""
        User.objects.create_user(
            username="artist",
            password=PASSWORD,
            name="Первый Владелец",
        )
        response = self.client.post(
            "/users/register/",
            VALID_DATA,
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Пользователь с таким именем уже существует.",
        )
        # Вторая запись с тем же логином не создана.
        self.assertEqual(
            User.objects.filter(username="artist").count(),
            1,
        )

    def test_mismatched_passwords_rejected(self):
        """Несовпадающие пароли отклоняются формой."""
        data = dict(VALID_DATA)
        data["password2"] = "Drugoi-parol-2027"
        response = self.client.post("/users/register/", data)
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Введенные пароли не совпадают.",
        )
        self.assertFalse(
            User.objects.filter(username="artist").exists(),
        )

    def test_weak_password_rejected_by_validators(self):
        """Простой пароль отклоняется валидаторами Django."""
        data = dict(VALID_DATA)
        data["password1"] = "12345678"
        data["password2"] = "12345678"
        response = self.client.post("/users/register/", data)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "широко распространён")
        self.assertFalse(
            User.objects.filter(username="artist").exists(),
        )

    def test_invalid_email_rejected(self):
        """Некорректный адрес почты отклоняется полем формы."""
        data = dict(VALID_DATA)
        data["email"] = "это-не-почта"
        response = self.client.post("/users/register/", data)
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            "Введите правильный адрес электронной почты.",
        )
        self.assertFalse(
            User.objects.filter(username="artist").exists(),
        )

    def test_email_required(self):
        """Электронная почта обязательна для восстановления."""
        data = dict(VALID_DATA)
        data["email"] = ""
        response = self.client.post("/users/register/", data)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Обязательное поле.")
        self.assertFalse(
            User.objects.filter(username="artist").exists(),
        )

    def test_name_stored_in_profile_field(self):
        """Имя для отображения сохраняется в поле name."""
        self.client.post("/users/register/", VALID_DATA)
        user = User.objects.get(username="artist")
        self.assertEqual(user.name, "Мария Художница")
        # __str__ модели возвращает имя для отображения.
        self.assertEqual(str(user), "Мария Художница")
