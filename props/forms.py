"""Формы приложения props (ПР11).

Форма загрузки фото предмета построена на ModelForm:
поля формируются по модели Prop, а после успешной проверки
файл сохраняется в медиакаталог (MEDIA_ROOT), путь к нему
записывается в поле photo.
"""

from django import forms

from .models import Prop


class PropPhotoForm(forms.ModelForm):
    """Форма загрузки и замены фотографии предмета.

    В форме только поле photo: остальные атрибуты предмета
    редактируются в админ-зоне (ПР10), а не в пользовательском
    интерфейсе. Представление передаёт в форму request.FILES,
    поэтому файл попадает на сервер только после проверки
    ImageField (Django убеждается, что файл распознаётся
    как изображение).
    """

    class Meta:
        model = Prop
        fields = ["photo"]
        labels = {
            "photo": "Фото предмета",
        }
        widgets = {
            "photo": forms.ClearableFileInput(
                attrs={"class": "form-control"},
            ),
        }
