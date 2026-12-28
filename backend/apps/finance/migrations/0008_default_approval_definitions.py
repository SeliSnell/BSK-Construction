from decimal import Decimal
from django.db import migrations


DEFAULT_ROUTES = (
    ("budget", "Project budget", "budgets-approve"),
    ("budget_revision", "Budget revision", "budgets-approve"),
    ("expense", "Expense", "payments-approve"),
    ("payment_request", "Payment request", "payments-approve"),
)


def create_default_routes(apps, schema_editor):
    Organization = apps.get_model("organizations", "Organization")
    ApprovalDefinition = apps.get_model("finance", "ApprovalDefinition")
    database = schema_editor.connection.alias
    for organization in Organization.objects.using(database).all():
        for record_type, label, permission in DEFAULT_ROUTES:
            ApprovalDefinition.objects.using(database).update_or_create(
                organization_id=organization.pk,
                record_type=record_type,
                name=f"Default {label} approval",
                defaults={
                    "minimum_amount": Decimal("0"),
                    "maximum_amount": None,
                    "approver_permission": permission,
                    "approval_level": 1,
                    "is_active": True,
                },
            )


def remove_default_routes(apps, schema_editor):
    ApprovalDefinition = apps.get_model("finance", "ApprovalDefinition")
    database = schema_editor.connection.alias
    ApprovalDefinition.objects.using(database).filter(
        name__startswith="Default ",
        name__endswith=" approval",
    ).delete()


class Migration(migrations.Migration):
    dependencies = [("finance", "0007_alter_budgetrevision_status")]

    operations = [migrations.RunPython(create_default_routes, remove_default_routes)]
