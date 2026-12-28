from django.db import migrations


def remove_approval_grants(apps, schema_editor):
    AccessPermission = apps.get_model("accounts", "AccessPermission")
    Role = apps.get_model("accounts", "Role")
    role = Role.objects.using(schema_editor.connection.alias).filter(
        code="finance-officer"
    ).first()
    if role is None:
        return
    permissions = AccessPermission.objects.using(schema_editor.connection.alias).filter(
        code__in=("payments-approve", "budgets-approve", "approvals-review")
    )
    role.permissions.remove(*permissions)


def restore_approval_grants(apps, schema_editor):
    AccessPermission = apps.get_model("accounts", "AccessPermission")
    Role = apps.get_model("accounts", "Role")
    role = Role.objects.using(schema_editor.connection.alias).filter(
        code="finance-officer"
    ).first()
    if role is None:
        return
    permissions = AccessPermission.objects.using(schema_editor.connection.alias).filter(
        code__in=("payments-approve", "budgets-approve", "approvals-review")
    )
    role.permissions.add(*permissions)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0012_project_manager_material_request_review")]

    operations = [
        migrations.RunPython(remove_approval_grants, restore_approval_grants),
    ]
