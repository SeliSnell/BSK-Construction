import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    """
    Add an optional worker FK to WorkforceDeployment.

    WorkforceDeployment originally linked only to system Users.
    Many on-site workers do not have system accounts, so this adds
    an optional reference to the workforce.Worker model.

    Either user or worker must be set; both may not be null together.
    The check constraint enforces this at the database level.
    """

    dependencies = [
        ("site_operations", "0006_siteobservation"),
        ("workforce", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="workforcedeployment",
            name="worker",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="deployments",
                to="workforce.worker",
                help_text="On-site worker without a system account. Set either user or worker, not neither.",
            ),
        ),
        migrations.AddConstraint(
            model_name="workforcedeployment",
            constraint=models.CheckConstraint(
                condition=~models.Q(
                    models.Q(("user__isnull", True), ("worker__isnull", True))
                ),
                name="workforce_deployment_user_or_worker_required",
            ),
        ),
    ]
