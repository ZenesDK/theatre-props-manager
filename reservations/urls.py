"""Маршруты приложения reservations."""

from django.urls import path

from . import views

app_name = "reservations"

urlpatterns = [
    # Список броней: классовое представление ListView (ПР13).
    path("", views.ReservationListView.as_view(), name="reservations"),
    path(
        "statistics/",
        views.statistics,
        name="statistics",
    ),
    # Создание брони: классовое представление CreateView (ПР13).
    # Статический путь размещён до маршрутов с динамическими
    # параметрами.
    path(
        "create/",
        views.ReservationCreateView.as_view(),
        name="reservation_create",
    ),
    path(
        "<int:reservation_id>/edit/",
        views.ReservationUpdateView.as_view(),
        name="reservation_update",
    ),
    path(
        "<int:reservation_id>/cancel/",
        views.reservation_cancel,
        name="reservation_cancel",
    ),
    # Карточка брони: классовое представление DetailView (ПР13).
    # Отмена выше осталась функциональной: POST-операция со сменой
    # статуса, DeleteView предметной областью запрещён.
    path(
        "<int:reservation_id>/",
        views.ReservationDetailView.as_view(),
        name="reservation_detail",
    ),
]
