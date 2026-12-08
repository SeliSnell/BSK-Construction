from django.db import migrations


def grant_executive_planning_view(apps, schema_editor):
    AccessPermission = apps.get_model("accounts", "AccessPermission")
    Role = apps.get_model("accounts", "Role")
    database = schema_editor.connection.alias
    permission = AccessPermission.objects.using(database).filter(code="planning-view").first()
    role = Role.objects.using(database).filter(code="executive-management").first()
    if role and permission:
        role.permissions.add(permission)


def revoke_executive_planning_view(apps, schema_editor):
    AccessPermission = apps.get_model("accounts", "AccessPermission")
    Role = apps.get_model("accounts", "Role")
    database = schema_editor.connection.alias
    permission = AccessPermission.objects.using(database).filter(code="planning-view").first()
    role = Role.objects.using(database).filter(code="executive-management").first()
    if role and permission:
        role.permissions.remove(permission)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0007_contractor_progress_submit_permission")]

    operations = [
        migrations.RunPython(
            grant_executive_planning_view,
            revoke_executive_planning_view,
        ),
    ]
