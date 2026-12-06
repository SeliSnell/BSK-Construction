from django.db import migrations


def add_contractor_progress_submit(apps, schema_editor):
    AccessPermission = apps.get_model("accounts", "AccessPermission")
    Role = apps.get_model("accounts", "Role")
    database = schema_editor.connection.alias
    permission, _ = AccessPermission.objects.using(database).update_or_create(
        code="contractor-progress-submit",
        defaults={
            "module": "contractors",
            "description": "Create and submit progress claims for assigned projects",
        },
    )
    role = Role.objects.using(database).filter(code="contractor-subcontractor").first()
    if role:
        role.permissions.add(permission)


def remove_contractor_progress_submit(apps, schema_editor):
    AccessPermission = apps.get_model("accounts", "AccessPermission")
    Role = apps.get_model("accounts", "Role")
    database = schema_editor.connection.alias
    permission = AccessPermission.objects.using(database).filter(
        code="contractor-progress-submit",
    ).first()
    role = Role.objects.using(database).filter(code="contractor-subcontractor").first()
    if role and permission:
        role.permissions.remove(permission)
    if permission:
        permission.delete()


class Migration(migrations.Migration):
    dependencies = [("accounts", "0006_goods_receive_permission")]

    operations = [
        migrations.RunPython(
            add_contractor_progress_submit,
            remove_contractor_progress_submit,
        ),
    ]
