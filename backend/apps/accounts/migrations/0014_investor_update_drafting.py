from django.db import migrations


def add_investor_update_drafting(apps, schema_editor):
    AccessPermission = apps.get_model("accounts", "AccessPermission")
    Role = apps.get_model("accounts", "Role")
    database = schema_editor.connection.alias
    permission, _ = AccessPermission.objects.using(database).update_or_create(
        code="investor-updates-draft",
        defaults={
            "module": "investor-relations",
            "description": "Draft and submit project investor updates for independent review.",
        },
    )
    view_permission, _ = AccessPermission.objects.using(database).update_or_create(
        code="investor-relations-view",
        defaults={
            "module": "investor-relations",
            "description": "View investor relationships within the authorized organization.",
        },
    )
    role = Role.objects.using(database).filter(code="project-manager").first()
    if role:
        role.permissions.add(permission)
        role.permissions.add(view_permission)


def remove_investor_update_drafting(apps, schema_editor):
    AccessPermission = apps.get_model("accounts", "AccessPermission")
    Role = apps.get_model("accounts", "Role")
    database = schema_editor.connection.alias
    permission = AccessPermission.objects.using(database).filter(
        code="investor-updates-draft"
    ).first()
    role = Role.objects.using(database).filter(code="project-manager").first()
    if role and permission:
        role.permissions.remove(permission)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0013_remove_finance_officer_approval_grants")]

    operations = [migrations.RunPython(add_investor_update_drafting, remove_investor_update_drafting)]
