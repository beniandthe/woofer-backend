from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("adoption", "0029_alter_wooferpayment_checkout_url"),
    ]

    operations = [
        migrations.AddField(
            model_name="adopterprofile",
            name="id_verification_last_checked_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="adopterprofile",
            name="id_verification_last_error",
            field=models.CharField(blank=True, default="", max_length=255),
        ),
        migrations.AddField(
            model_name="adopterprofile",
            name="id_verification_provider",
            field=models.CharField(blank=True, default="", max_length=32),
        ),
        migrations.AddField(
            model_name="adopterprofile",
            name="id_verification_verified_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="adopterprofile",
            name="stripe_identity_last_verification_report_id",
            field=models.CharField(blank=True, default="", max_length=255),
        ),
        migrations.AddField(
            model_name="adopterprofile",
            name="stripe_identity_verification_session_id",
            field=models.CharField(blank=True, default="", max_length=255),
        ),
    ]
