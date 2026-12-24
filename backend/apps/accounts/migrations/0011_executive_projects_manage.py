from django.db import migrations


def grant_executive_projects_manage(apps, schema_editor):
    AccessPermission = apps.get_model("accounts", "AccessPermission")
    Role = apps.get_model("accounts", "Role")
    database = schema_editor.connection.alias
    permission = AccessPermission.objects.using(database).filter(
        code="projects-manage"
    ).first()
    role = Role.objects.using(database).filter(
        code="executive-management"
    ).first()
    if role and permission:
        role.permissions.add(permission)


def revoke_executive_projects_manage(apps, schema_editor):
    AccessPermission = apps.get_model("accounts", "AccessPermission")
    Role = apps.get_model("accounts", "Role")
    database = schema_editor.connection.alias
    permission = AccessPermission.objects.using(database).filter(
        code="projects-manage"
    ).first()
    role = Role.objects.using(database).filter(
        code="executive-management"
    ).first()
    if role and permission:
        role.permissions.remove(permission)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0010_executive_quality_view")]

    operations = [
        migrations.RunPython(
            grant_executive_projects_manage,
            revoke_executive_projects_manage,
        )
    ]
