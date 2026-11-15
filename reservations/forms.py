"""Формы приложения reservations (ПР11).

Пользовательский ввод описывается классами Django Forms
отдельно от представлений: поля, подписи, виджеты и правила
проверки задаются в одном месте. Форма фильтрации — обычная
forms.Form: её значения уточняют выборку и не сохраняются
в базе данных. Формы создания и редактирования брони —
ModelForm на основе модели Reservation.
"""

from django import forms

from props.models import Prop
from reservations.models import Production


class ReservationFilterForm(forms.Form):
    """Форма фильтрации списка бронирований.

    Имена полей совпадают с прежними GET-параметрами
    страницы (date, prop, production, sort), поэтому ссылки
    пагинации и закладки продолжают работать. Параметр page
    в форму не входит: он относится к пагинации, а не к
    условиям фильтрации, и обрабатывается в представлении
    через request.GET.
    """

    date = forms.DateField(
        required=False,
        label="Дата",
        widget=forms.DateInput(
            attrs={
                "type": "date",
                "class": "form-control",
            },
        ),
    )
    prop = forms.ModelChoiceField(
        queryset=Prop.objects.order_by("name"),
        required=False,
        label="Предмет",
        empty_label="Все предметы",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    production = forms.ModelChoiceField(
        queryset=Production.objects.order_by("title"),
        required=False,
        label="Постановка",
        empty_label="Все постановки",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    sort = forms.ChoiceField(
        required=False,
        label="Сортировка",
        choices=[
            ("date", "По дате"),
            ("prop", "По предмету"),
            ("production", "По постановке"),
        ],
        widget=forms.Select(attrs={"class": "form-select"}),
    )
