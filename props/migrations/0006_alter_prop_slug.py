"""Уникальность URL-идентификаторов предметов (ПР10).

Поле slug переводится в unique=True ПОСЛЕ миграции
заполнения 0005: сначала существующие записи получают
уникальные значения, затем включается ограничение.
"""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("props", "0005_populate_prop_slugs"),
    ]

    operations = [
        migrations.AlterField(
            model_name="prop",
            name="slug",
            field=models.SlugField(
                editable=False,
                max_length=210,
                unique=True,
                verbose_name="URL-идентификатор",
            ),
        ),
    ]
