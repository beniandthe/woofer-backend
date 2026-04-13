from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("adoption", "0014_petseen_reason_code_petseen_reason_note_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="organization",
            name="adoption_process",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="organization",
            name="adoption_url",
            field=models.URLField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="organization",
            name="is_common_application_accepted",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="organization",
            name="meet_pets",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="pet",
            name="adoption_fee",
            field=models.CharField(blank=True, default="", max_length=120),
        ),
        migrations.AddField(
            model_name="pet",
            name="adoption_requirements",
            field=models.JSONField(blank=True, default=list),
        ),
    ]
