from django.db import migrations


PERMISSIONS = {
    "equipment-view": ("site-operations", "View project equipment usage"),
    "equipment-manage": ("site-operations", "Manage project equipment usage"),
}

ROLE_GRANTS = {
    "equipment-view": (
        "super-administrator",
        "executive-management",
        "project-manager",
        "site-engineer-supervisor",
    ),
    "equipment-manage": (
        "super-administrator",
        "project-manager",
        "site-engineer-supervisor",
    ),
}


def add_equipment_permissions(apps, schema_editor):
    database = schema_editor.connection.alias
    Permission = apps.get_model("accounts", "AccessPermission")
    Role = apps.get_model("accounts", "Role")
    for code, (module, description) in PERMISSIONS.items():
        permission, _ = Permission.objects.using(database).update_or_create(
            code=code,
            defaults={"module": module, "description": description},
        )
        for role_code in ROLE_GRANTS[code]:
            role = Role.objects.using(database).filter(code=role_code).first()
            if role is not None:
                role.permissions.add(permission)


def remove_equipment_permissions(apps, schema_editor):
    database = schema_editor.connection.alias
    Permission = apps.get_model("accounts", "AccessPermission")
    Role = apps.get_model("accounts", "Role")
    for code, role_codes in ROLE_GRANTS.items():
        permission = Permission.objects.using(database).filter(code=code).first()
        if permission is None:
            continue
        for role_code in role_codes:
            role = Role.objects.using(database).filter(code=role_code).first()
            if role is not None:
                role.permissions.remove(permission)
        permission.delete()


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0003_role_is_active"),
    ]

    operations = [
        migrations.RunPython(
            add_equipment_permissions,
            remove_equipment_permissions,
        ),
    ]
