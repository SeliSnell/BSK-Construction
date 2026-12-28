from django.db import migrations


def grant_project_manager_material_request_review(apps, schema_editor):
    AccessPermission = apps.get_model("accounts", "AccessPermission")
    Role = apps.get_model("accounts", "Role")
    database = schema_editor.connection.alias
    permission = AccessPermission.objects.using(database).filter(
        code="procurement-manage"
    ).first()
    role = Role.objects.using(database).filter(code="project-manager").first()
    if role and permission:
        role.permissions.add(permission)


def revoke_project_manager_material_request_review(apps, schema_editor):
    AccessPermission = apps.get_model("accounts", "AccessPermission")
    Role = apps.get_model("accounts", "Role")
    database = schema_editor.connection.alias
    permission = AccessPermission.objects.using(database).filter(
        code="procurement-manage"
    ).first()
    role = Role.objects.using(database).filter(code="project-manager").first()
    if role and permission:
        role.permissions.remove(permission)


class Migration(migrations.Migration):
    dependencies = [("accounts", "0011_executive_projects_manage")]

    operations = [
        migrations.RunPython(
            grant_project_manager_material_request_review,
            revoke_project_manager_material_request_review,
        )
    ]
