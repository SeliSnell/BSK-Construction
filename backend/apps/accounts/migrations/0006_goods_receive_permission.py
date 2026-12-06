from django.db import migrations


def add_goods_receive(apps, schema_editor):
    Permission = apps.get_model("accounts", "AccessPermission")
    Role = apps.get_model("accounts", "Role")
    database = schema_editor.connection.alias
    permission, _ = Permission.objects.using(database).update_or_create(
        code="goods-receive",
        defaults={"module": "procurement", "description": "Confirm goods received for assigned projects"},
    )
    for role_code in ("site-engineer-supervisor", "procurement-officer"):
        role = Role.objects.using(database).filter(code=role_code).first()
        if role:
            role.permissions.add(permission)


def remove_goods_receive(apps, schema_editor):
    Permission = apps.get_model("accounts", "AccessPermission")
    Permission.objects.using(schema_editor.connection.alias).filter(code="goods-receive").delete()


class Migration(migrations.Migration):
    dependencies = [("accounts", "0005_material_consumption_permissions")]
    operations = [migrations.RunPython(add_goods_receive, remove_goods_receive)]
