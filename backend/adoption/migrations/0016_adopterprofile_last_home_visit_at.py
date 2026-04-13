from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("adoption", "0015_pet_adoption_fields_and_org_process_fields"),
    ]

    operations = [
        migrations.AddField(
            model_name="adopterprofile",
            name="last_home_visit_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
