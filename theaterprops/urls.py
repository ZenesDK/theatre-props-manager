"""Корневая маршрутизация Django-проекта TheaterProps.

Файл подключает маршруты приложений функцией include():
часть адреса указывается здесь, оставшаяся - в urls.py
приложения (распределение адресов по приложениям).
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

handler404 = "homepage.views.page_not_found"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("homepage.urls")),
    path("props/", include("props.urls")),
    path("reservations/", include("reservations.urls")),
    path("users/", include("users.urls")),
]

# Маршруты панели отладки подключаются только в режиме
# отладки (ПР10): в production-конфигурации их не должно быть.
if settings.DEBUG:
    urlpatterns += [
        path(
            "__debug__/",
            include("debug_toolbar.urls"),
        ),
    ]
    # Раздача медиафайлов (загруженные фото предметов, ПР11)
    # только для режима разработки; в рабочей среде файлы
    # раздаёт веб-сервер.
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
    )
