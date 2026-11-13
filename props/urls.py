"""Маршруты приложения props.

Подробная страница предмета открывается по текстовому
URL-идентификатору (slug), который формирует модель:
path("", views.props, name="props"),
path("available/", views.available, name="available"),
path("movements/", views.movements, name="movements"),
path("<slug:slug>/", views.prop_detail, name="prop_detail"),
"""

from django.urls import path

from . import views

app_name = "props"

urlpatterns = [
    path("", views.props, name="props"),
    path("available/", views.available, name="available"),
    path("movements/", views.movements, name="movements"),
    path("<slug:slug>/", views.prop_detail, name="prop_detail"),
]
