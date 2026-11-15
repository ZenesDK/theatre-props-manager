"""Формы приложения reservations (ПР11).

Пользовательский ввод описывается классами Django Forms
отдельно от представлений: поля, подписи, виджеты и правила
проверки задаются в одном месте. Форма фильтрации — обычная
forms.Form: её значения уточняют выборку и не сохраняются
в базе данных. Формы создания и редактирования брони —
ModelForm на основе модели Reservation.
"""

from django import forms
from django.utils import timezone

from props.models import Prop
from reservations.models import Production, Reservation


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
            # Формат ISO совпадает с ожиданиями input type=date:
            # иначе локализованное значение (дд.мм.гггг) не
            # отобразится в календаре браузера.
            format="%Y-%m-%d",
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


class ReservationForm(forms.ModelForm):
    """Форма создания и редактирования бронирования.

    ModelForm на основе модели Reservation: поля формы
    формируются по модели, после успешной проверки объект
    сохраняется методом save(). Поле status в форму не входит:
    начальный статус новой брони (ACTIVE) задаётся моделью,
    смена статуса выполняется отдельными операциями (отмена
    и завершение), а не пользователем формы.
    """

    class Meta:
        model = Reservation
        # Явный список полей вместо "__all__": пользователь
        # управляет только предметными данными брони.
        fields = [
            "prop",
            "production",
            "reserved_by",
            "reservation_date",
        ]
        labels = {
            "prop": "Предмет",
            "production": "Постановка",
            "reserved_by": "Оформил",
            "reservation_date": "Дата бронирования",
        }
        help_texts = {
            "prop": (
                "Предмет реквизита, который нужен постановке."
            ),
            "production": (
                "Постановка, под которую бронируется предмет."
            ),
            "reserved_by": (
                "Сотрудник, оформивший бронь; можно не указывать."
            ),
        }
        widgets = {
            "prop": forms.Select(attrs={"class": "form-select"}),
            "production": forms.Select(
                attrs={"class": "form-select"}
            ),
            "reserved_by": forms.Select(
                attrs={"class": "form-select"}
            ),
            "reservation_date": forms.DateInput(
                # ISO-формат для input type=date (см. форму
                # фильтрации): иначе локализованное значение
                # не отобразится в календаре браузера.
                format="%Y-%m-%d",
                attrs={
                    "type": "date",
                    "class": "form-control",
                },
            ),
        }

    def clean_prop(self):
        """Проверить, что предмет можно бронировать.

        Признак bookable вычисляется СУБД по статусу предмета
        (GeneratedField, ПР10): утерянные и списанные предметы
        не подходят для новой брони. Проверка относится
        к отдельному полю, поэтому выполняется методом
        clean_<field>().
        """
        prop = self.cleaned_data["prop"]
        if prop is not None and not prop.bookable:
            raise forms.ValidationError(
                "Этот предмет нельзя забронировать: "
                "он утерян или списан.",
            )
        return prop

    def clean_reservation_date(self):
        """Запретить бронирование задним числом.

        Правило применяется при создании новой брони
        (у формы ещё нет экземпляра модели). При редактировании
        существующей записи прошедшая дата допустима: брони,
        перенесённые из базы ПР7, имеют исторические даты,
        и без этой оговорки их нельзя было бы сохранить
        без изменений.
        """
        reservation_date = self.cleaned_data["reservation_date"]
        if (
            self.instance.pk is None
            and reservation_date < timezone.now().date()
        ):
            raise forms.ValidationError(
                "Нельзя создать бронирование на прошедшую дату.",
            )
        return reservation_date
