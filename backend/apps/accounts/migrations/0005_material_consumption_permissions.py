from django.db import migrations


PERMISSIONS = {
    "materials-consumption-view": (
        "site-operations",
        "View project material consumption records",
    ),
    "materials-consumption-manage": (
        "site-operations",
        "Manage project material consumption records",
    ),
}

ROLE_GRANTS = {
    "materials-consumption-view": (
        "super-administrator",
        "executive-management",
        "project-manager",
        "site-engineer-supervisor",
    ),
    "materials-consumption-manage": (
        "super-administrator",
        "project-manager",
        "site-engineer-supervisor",
    ),
}


def add_material_consumption_permissions(apps, schema_editor):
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


def remove_material_consumption_permissions(apps, schema_editor):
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
        ("accounts", "0004_equipment_permissions"),
    ]

    operations = [
        migrations.RunPython(
            add_material_consumption_permissions,
            remove_material_consumption_permissions,
        ),
    ]
