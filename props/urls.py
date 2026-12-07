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
    # Загрузка фото предмета: статический маршрут до
    # маршрута карточки, чтобы slug не перехватил слово photo.
    path("<slug:slug>/photo/", views.prop_photo, name="prop_photo"),
    # Карточка предмета: классовое представление DetailView (ПР13),
    # объект выбирается по slug (slug_field/slug_url_kwarg).
    path("<slug:slug>/", views.PropDetailView.as_view(), name="prop_detail"),
]
