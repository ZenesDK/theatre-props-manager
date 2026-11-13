"""Вычисляемое поле bookable у предмета (ПР10).

GeneratedField с db_persist=True: значение вычисляется
и хранится на стороне базы данных и пересчитывается СУБД
при изменении статуса предмета.
"""

from django.db import migrations, models
from django.db.models import Case, Value, When


class Migration(migrations.Migration):

    dependencies = [
        ("props", "0006_alter_prop_slug"),
    ]

    operations = [
        migrations.AddField(
            model_name="prop",
            name="bookable",
            field=models.GeneratedField(
                db_persist=True,
                expression=Case(
                    When(
                        status__in=["утерян", "списан"],
                        then=Value(False),
                    ),
                    default=Value(True),
                    output_field=models.BooleanField(),
                ),
                output_field=models.BooleanField(),
                verbose_name="Годен к бронированию",
            ),
        ),
    ]
