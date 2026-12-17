from django.db import migrations


def add_permissions(apps, schema_editor):
    AccessPermission = apps.get_model("accounts", "AccessPermission")
    Role = apps.get_model("accounts", "Role")

    view_permission, _ = AccessPermission.objects.using(schema_editor.connection.alias).get_or_create(
        code="investor-relations-view",
        defaults={
            "module": "investor-relations",
            "description": "View investor relationships within the authorized organization.",
        },
    )
    manage_permission, _ = AccessPermission.objects.using(schema_editor.connection.alias).get_or_create(
        code="investor-relations-manage",
        defaults={
            "module": "investor-relations",
            "description": "Create, edit, suspend, and revoke investor relationships.",
        },
    )

    for role_code in ("super-administrator", "executive-management"):
        role = Role.objects.using(schema_editor.connection.alias).filter(code=role_code).first()
        if role:
            role.permissions.add(view_permission, manage_permission)


def remove_permissions(apps, schema_editor):
    AccessPermission = apps.get_model("accounts", "AccessPermission")
    AccessPermission.objects.using(schema_editor.connection.alias).filter(
        code__in=("investor-relations-view", "investor-relations-manage")
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("investor_relations", "0001_initial"),
        ("accounts", "0008_executive_planning_view"),
    ]

    operations = [
        migrations.RunPython(add_permissions, remove_permissions),
    ]
