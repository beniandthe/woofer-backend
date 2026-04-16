from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("adoption", "0021_delete_petseen"),
    ]

    operations = [
        migrations.AddField(
            model_name="adopterprofile",
            name="housing_status",
            field=models.CharField(
                choices=[("OWN", "Own"), ("RENT", "Rent"), ("OTHER", "Other")],
                default="OTHER",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="adopterprofile",
            name="work_schedule",
            field=models.CharField(
                choices=[
                    ("REMOTE", "Remote"),
                    ("HYBRID", "Hybrid"),
                    ("ONSITE", "Onsite"),
                    ("FLEXIBLE", "Flexible"),
                    ("SHIFT", "Shift"),
                    ("OTHER", "Other"),
                ],
                default="OTHER",
                max_length=20,
            ),
        ),
    ]
