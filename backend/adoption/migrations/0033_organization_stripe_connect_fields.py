from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("adoption", "0032_applicationmessage_applicationpaymentrequest_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="organization",
            name="stripe_connect_details_submitted",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="organization",
            name="stripe_connect_last_checked_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="organization",
            name="stripe_connect_last_error",
            field=models.CharField(blank=True, default="", max_length=255),
        ),
        migrations.AddField(
            model_name="organization",
            name="stripe_connect_onboarding_started_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="organization",
            name="stripe_connect_payouts_enabled",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="organization",
            name="stripe_connect_ready_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="organization",
            name="stripe_connect_requirements",
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.AddField(
            model_name="organization",
            name="stripe_connect_status",
            field=models.CharField(
                choices=[
                    ("NOT_STARTED", "Not Started"),
                    ("ONBOARDING", "Onboarding"),
                    ("ACTION_REQUIRED", "Action Required"),
                    ("READY", "Ready"),
                ],
                default="NOT_STARTED",
                max_length=24,
            ),
        ),
        migrations.AddField(
            model_name="organization",
            name="stripe_connect_transfers_enabled",
            field=models.BooleanField(default=False),
        ),
    ]
