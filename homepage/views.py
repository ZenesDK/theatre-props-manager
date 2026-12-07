"""Представления приложения homepage (ПР13).

Главная страница переведена на классовое представление
TemplateView: шаблон отображается без получения объектов
модели, заголовок задаётся примесью DataMixin. HTML формируется
шаблонами Django: homepage/index.html и 404.html наследуют
базовый шаблон templates/base.html.
"""

from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.views.generic import TemplateView

from theaterprops.utils import DataMixin


class IndexView(DataMixin, TemplateView):
    """Главная страница: статичный шаблон без объекта модели.

    TemplateView предназначен для страниц, содержание которых
    формируется из шаблона: классу достаточно атрибута
    template_name. Заголовок страницы задаётся атрибутом
    title_page примеси и попадает в контекст автоматически
    (extra_context), без переопределения get_context_data().
    """

    template_name = "homepage/index.html"
    title_page = "Главная"


def page_not_found(
    request,
    exception: Http404,
) -> HttpResponse:
    """Собственная страница 404 (handler404 в urls.py).

    Обработчик остался функциональным: handler404 подключается
    строкой имени функции, классовое представление здесь
    преимуществ не даёт.
    """
    return render(request, "404.html", status=404)
