from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("adoption", "0028_wooferpayment"),
    ]

    operations = [
        migrations.AlterField(
            model_name="wooferpayment",
            name="checkout_url",
            field=models.URLField(blank=True, default="", max_length=2000),
        ),
    ]
