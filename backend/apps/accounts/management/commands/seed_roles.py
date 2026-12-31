import importlib

from django.apps import apps
from django.core.management.base import BaseCommand
from django.db import DEFAULT_DB_ALIAS, router
from django.db.migrations.operations import RunPython

from apps.accounts.models import Role

# Data migrations that populate AccessPermission / Role / role permission
# grants. They are replayed here because a database restored or migrated
# with --fake can end up with the schema but no seeded access data.
DATA_MIGRATIONS = (
    "0002_seed_access_roles",
    "0004_equipment_permissions",
    "0005_material_consumption_permissions",
    "0006_goods_receive_permission",
    "0007_contractor_progress_submit_permission",
    "0008_executive_planning_view",
    "0009_executive_site_reports_review",
    "0010_executive_quality_view",
    "0011_executive_projects_manage",
    "0012_project_manager_material_request_review",
    "0013_remove_finance_officer_approval_grants",
    "0014_investor_update_drafting",
)


class _AliasConnection:
    def __init__(self, alias):
        self.alias = alias


class _SchemaEditorShim:
    """Minimal stand-in for schema_editor; the data migrations only read
    schema_editor.connection.alias."""

    def __init__(self, alias):
        self.connection = _AliasConnection(alias)


def seed_system_roles():
    """Idempotently (re)create system roles and permission grants."""
    alias = router.db_for_write(Role) or DEFAULT_DB_ALIAS
    schema_editor = _SchemaEditorShim(alias)
    for migration_name in DATA_MIGRATIONS:
        module = importlib.import_module(
            f"apps.accounts.migrations.{migration_name}"
        )
        for operation in module.Migration.operations:
            if isinstance(operation, RunPython):
                operation.code(apps, schema_editor)


class Command(BaseCommand):
    help = "Seed or repair system roles and permission grants."

    def handle(self, *args, **options):
        seed_system_roles()
        self.stdout.write(self.style.SUCCESS("System roles and permissions seeded."))
