"""Маршруты приложения reservations."""

from django.urls import path

from . import views

app_name = "reservations"

urlpatterns = [
    path("", views.reservations, name="reservations"),
    path(
        "statistics/",
        views.statistics,
        name="statistics",
    ),
    # Маршрут создания брони: статический путь размещён
    # до маршрутов с динамическими параметрами.
    path(
        "create/",
        views.reservation_create,
        name="reservation_create",
    ),
    path(
        "<int:reservation_id>/edit/",
        views.reservation_update,
        name="reservation_update",
    ),
    path(
        "<int:reservation_id>/cancel/",
        views.reservation_cancel,
        name="reservation_cancel",
    ),
    path(
        "<int:reservation_id>/",
        views.reservation_detail,
        name="reservation_detail",
    ),
]
