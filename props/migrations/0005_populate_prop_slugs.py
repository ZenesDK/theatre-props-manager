"""Заполнение URL-идентификаторов предметов (ПР10).

Названия предметов русские, поэтому перед формированием
slug название транслитерируется функцией unidecode.
К базовой части добавляется первичный ключ: у разных
предметов могут быть одинаковые названия (например, два
предмета «Палка» в данных проекта), и суффикс делает
идентификаторы уникальными.
"""

from django.db import migrations
from django.utils.text import slugify
from unidecode import unidecode


def populate_prop_slugs(apps, schema_editor):
    """Заполнить slug всех предметов в стабильном порядке."""
    # Историческая модель соответствует состоянию базы
    # на момент миграции.
    Prop = apps.get_model("props", "Prop")
    for prop in Prop.objects.all().order_by("pk"):
        # Переводим название в латиницу.
        transliterated_name = unidecode(prop.name)
        # Формируем базовую часть slug.
        base_slug = slugify(transliterated_name) or "prop"
        # Добавляем первичный ключ: названия могут совпадать.
        prop.slug = f"{base_slug}-{prop.pk}"
        # Сохраняем только изменяемое поле.
        prop.save(update_fields=["slug"])


class Migration(migrations.Migration):

    dependencies = [
        ("props", "0004_prop_slug"),
    ]

    operations = [
        migrations.RunPython(
            populate_prop_slugs,
            migrations.RunPython.noop,
        ),
    ]
