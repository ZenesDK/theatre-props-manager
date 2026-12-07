"""Тесты групп, разрешений и контекстного процессора (ПР14).

Проверяют: существование пользовательского разрешения
reservations.cancel_reservation (Meta модели Booking... -
Reservation), работу механизма прав Django - назначение
разрешений группой и индивидуально, из кода (менеджеры
user.groups и user.user_permissions), признак is_manager
контекстного процессора и бейдж «Менеджер» в навигации.
"""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase

User = get_user_model()


class CustomPermissionTests(TestCase):
    """Пользовательское разрешение модели Reservation."""

    def test_cancel_reservation_permission_exists(self):
        """Разрешение reservations.cancel_reservation создано."""
        self.assertTrue(
            Permission.objects.filter(
                codename="cancel_reservation",
                content_type__app_label="reservations",
            ).exists(),
        )

    def test_standard_permissions_created(self):
        """Стандартные разрешения view/change/add/delete есть."""
        codenames = set(
            Permission.objects.filter(
                content_type__app_label="reservations",
                content_type__model="reservation",
            ).values_list("codename", flat=True),
        )
        self.assertLessEqual(
            {"view_reservation", "change_reservation",
             "add_reservation", "delete_reservation",
             "cancel_reservation"},
            codenames,
        )


class GroupPermissionTests(TestCase):
    """Управление правами через группы и из кода."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="rekvizitor",
            password="Parol-2026-kremlin",
            name="Анна Реквизитор",
        )
        cls.other_user = User.objects.create_user(
            username="artist",
            password="Parol-2026-kremlin",
            name="Мария Художница",
        )

    def test_regular_user_has_no_permissions(self):
        """Обычный пользователь не имеет прав менеджера."""
        self.assertFalse(
            self.user.has_perm("reservations.change_reservation"),
        )
        self.assertFalse(
            self.user.has_perm("reservations.cancel_reservation"),
        )

    def test_group_grants_permissions(self):
        """Группа «Менеджеры бронирований» даёт права члену."""
        managers = Group.objects.create(
            name="Менеджеры бронирований",
        )
        managers.permissions.set(
            Permission.objects.filter(
                codename__in=(
                    "view_reservation",
                    "change_reservation",
                ),
                content_type__app_label="reservations",
            ),
        )
        self.user.groups.add(managers)
        fresh = User.objects.get(pk=self.user.pk)
        self.assertTrue(
            fresh.has_perm("reservations.change_reservation"),
        )
        self.assertFalse(
            fresh.has_perm("reservations.cancel_reservation"),
        )
        # Другой пользователь без группы остаётся без прав.
        self.assertFalse(
            self.other_user.has_perm(
                "reservations.change_reservation",
            ),
        )

    def test_individual_permissions_from_code(self):
        """Индивидуальное разрешение добавляется и удаляется из кода.

        После изменения прав пользователь перевыбирается из базы
        (objects.get по pk) - как новый объект при обработке
        нового запроса: права пользователя загружаются из базы
        при каждом запросе, а на том же объекте в рамках одного
        процесса has_perm() видит кэшированное значение
        (кэш хранится в атрибутах _perm_cache пользователя).
        """
        perm = Permission.objects.get(
            codename="cancel_reservation",
            content_type__app_label="reservations",
        )
        self.user.user_permissions.add(perm)
        fresh = User.objects.get(pk=self.user.pk)
        self.assertTrue(
            fresh.has_perm("reservations.cancel_reservation"),
        )
        self.user.user_permissions.remove(perm)
        fresh = User.objects.get(pk=self.user.pk)
        self.assertFalse(
            fresh.has_perm("reservations.cancel_reservation"),
        )

    def test_permission_cache_same_object(self):
        """На том же объекте права кэшируются до нового запроса.

        Снимок кэша Django: кэш прав (_perm_cache) заполняется
        при первой проверке has_perm(). После последующих
        изменений прав (remove) проверки на ПРЕЖНЕМ объекте
        видят кэшированное значение, а на перевыбранном из
        базы - актуальное. Именно поэтому в shell для проверки
        прав после изменений создаётся новый объект или
        выполняется новый запрос.
        """
        perm = Permission.objects.get(
            codename="cancel_reservation",
            content_type__app_label="reservations",
        )
        self.user.user_permissions.add(perm)
        # Первая проверка заполняет кэш прав объекта.
        self.assertTrue(
            self.user.has_perm("reservations.cancel_reservation"),
        )
        self.user.user_permissions.remove(perm)
        # На том же объекте виден кэш: разрешение "ещё есть".
        self.assertTrue(
            self.user.has_perm("reservations.cancel_reservation"),
        )
        # Новый объект из базы - актуальный набор прав.
        fresh = User.objects.get(pk=self.user.pk)
        self.assertFalse(
            fresh.has_perm("reservations.cancel_reservation"),
        )

    def test_leaving_group_revokes_permissions(self):
        """Исключение из группы отбирает права группы."""
        managers = Group.objects.create(
            name="Менеджеры бронирований",
        )
        managers.permissions.set(
            Permission.objects.filter(
                codename="change_reservation",
                content_type__app_label="reservations",
            ),
        )
        self.user.groups.add(managers)
        fresh = User.objects.get(pk=self.user.pk)
        self.assertTrue(
            fresh.has_perm("reservations.change_reservation"),
        )
        # groups.clear() освобождает набор групп пользователя.
        self.user.groups.clear()
        fresh = User.objects.get(pk=self.user.pk)
        self.assertFalse(
            fresh.has_perm("reservations.change_reservation"),
        )


class ManagerContextProcessorTests(TestCase):
    """Контекстный процессор передаёт is_manager в шаблоны."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="rekvizitor",
            password="Parol-2026-kremlin",
            name="Анна Реквизитор",
        )
        cls.managers = Group.objects.create(
            name="Менеджеры бронирований",
        )
        cls.managers.permissions.set(
            Permission.objects.filter(
                codename="change_reservation",
                content_type__app_label="reservations",
            ),
        )

    def test_anonymous_has_no_badge(self):
        """Гость не видит бейдж «Менеджер»."""
        response = self.client.get("/")
        self.assertNotContains(response, "Менеджер")

    def test_regular_user_has_no_badge(self):
        """Обычный пользователь не видит бейдж."""
        self.client.force_login(self.user)
        response = self.client.get("/")
        self.assertNotContains(response, "Менеджер")

    def test_manager_sees_badge(self):
        """Член группы менеджеров видит бейдж в навигации."""
        self.user.groups.add(self.managers)
        self.client.force_login(self.user)
        response = self.client.get("/")
        self.assertContains(response, "Менеджер")
