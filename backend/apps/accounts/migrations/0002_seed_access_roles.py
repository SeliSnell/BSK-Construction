from django.db import migrations


PERMISSIONS = {
    "organizations-manage": ("organizations", "Manage organizations and departments"),
    "users-manage": ("accounts", "Manage user accounts"),
    "roles-manage": ("accounts", "Manage roles and permission grants"),
    "audit-view": ("audit", "View authorized audit history"),
    "projects-view": ("projects", "View projects within the assigned scope"),
    "projects-manage": ("projects", "Create and manage projects"),
    "planning-view": ("planning", "View project plans and schedules"),
    "planning-manage": ("planning", "Manage work packages, tasks, and milestones"),
    "tasks-progress-submit": ("tasks", "Submit progress for assigned tasks"),
    "site-reports-submit": ("site-operations", "Submit site reports"),
    "site-reports-review": ("site-operations", "Review site reports"),
    "workforce-view": ("workforce", "View workforce information"),
    "workforce-manage": ("workforce", "Manage workforce deployment"),
    "contractors-view": ("contractors", "View assigned contractor information"),
    "contractors-manage": ("contractors", "Manage contractors and assignments"),
    "contracts-view": ("contractors", "View assigned contract information"),
    "suppliers-manage": ("procurement", "Manage suppliers"),
    "procurement-view": ("procurement", "View procurement records"),
    "procurement-manage": ("procurement", "Manage procurement records"),
    "purchase-requests-submit": ("procurement", "Submit purchase requests"),
    "purchase-requests-approve": ("procurement", "Approve purchase requests"),
    "inventory-view": ("inventory", "View inventory records"),
    "inventory-manage": ("inventory", "Manage inventory and stock movements"),
    "materials-request": ("inventory", "Request project materials"),
    "finance-view": ("finance", "View authorized financial information"),
    "finance-manage": ("finance", "Manage project financial records"),
    "payments-submit": ("finance", "Submit payment requests"),
    "payments-approve": ("finance", "Approve payment requests"),
    "budgets-approve": ("finance", "Approve project budgets and revisions"),
    "approvals-review": ("approvals", "Review approval requests"),
    "approvals-configure": ("approvals", "Configure approval workflows"),
    "issues-view": ("issues", "View issues and risks"),
    "issues-manage": ("issues", "Create and manage issues and risks"),
    "quality-view": ("quality", "View quality and safety observations"),
    "quality-manage": ("quality", "Manage inspections and corrective actions"),
    "documents-view": ("documents", "View documents within the assigned scope"),
    "documents-manage": ("documents", "Upload and manage documents"),
    "reports-view": ("reporting", "View authorized reports"),
}

ROLE_PERMISSIONS = {
    "super-administrator": tuple(PERMISSIONS),
    "executive-management": (
        "projects-view",
        "procurement-view",
        "inventory-view",
        "workforce-view",
        "contractors-view",
        "finance-view",
        "payments-approve",
        "budgets-approve",
        "purchase-requests-approve",
        "approvals-review",
        "issues-view",
        "documents-view",
        "reports-view",
        "audit-view",
    ),
    "project-manager": (
        "projects-view",
        "projects-manage",
        "planning-view",
        "planning-manage",
        "site-reports-review",
        "workforce-view",
        "workforce-manage",
        "contractors-view",
        "contractors-manage",
        "procurement-view",
        "inventory-view",
        "finance-view",
        "purchase-requests-submit",
        "payments-submit",
        "issues-view",
        "issues-manage",
        "quality-view",
        "quality-manage",
        "documents-view",
        "documents-manage",
        "reports-view",
    ),
    "site-engineer-supervisor": (
        "projects-view",
        "planning-view",
        "site-reports-submit",
        "workforce-view",
        "workforce-manage",
        "contractors-view",
        "materials-request",
        "issues-view",
        "issues-manage",
        "quality-view",
        "quality-manage",
        "documents-view",
        "documents-manage",
    ),
    "procurement-officer": (
        "projects-view",
        "contractors-view",
        "suppliers-manage",
        "procurement-view",
        "procurement-manage",
        "purchase-requests-submit",
        "inventory-view",
        "inventory-manage",
        "materials-request",
        "documents-view",
        "documents-manage",
        "reports-view",
    ),
    "finance-officer": (
        "projects-view",
        "finance-view",
        "finance-manage",
        "payments-submit",
        "payments-approve",
        "budgets-approve",
        "approvals-review",
        "documents-view",
        "documents-manage",
        "reports-view",
    ),
    "contractor-subcontractor": (
        "projects-view",
        "planning-view",
        "tasks-progress-submit",
        "contracts-view",
        "issues-view",
        "issues-manage",
        "documents-view",
        "documents-manage",
    ),
}

ROLE_NAMES = {
    "super-administrator": ("Super Administrator", "Full platform administration."),
    "executive-management": ("Executive Management", "Organization-wide oversight."),
    "project-manager": ("Project Manager", "Manage assigned construction projects."),
    "site-engineer-supervisor": (
        "Site Engineer / Site Supervisor",
        "Record and coordinate assigned site activities.",
    ),
    "procurement-officer": ("Procurement Officer", "Manage assigned procurement activity."),
    "finance-officer": ("Finance Officer", "Manage authorized financial records."),
    "contractor-subcontractor": (
        "Contractor / Subcontractor",
        "Access assigned project work and submit progress.",
    ),
}


def seed_access_roles(apps, schema_editor):
    database = schema_editor.connection.alias
    Permission = apps.get_model("accounts", "AccessPermission")
    Role = apps.get_model("accounts", "Role")

    permission_records = {}
    for code, (module, description) in PERMISSIONS.items():
        permission, _ = Permission.objects.using(database).update_or_create(
            code=code,
            defaults={"module": module, "description": description},
        )
        permission_records[code] = permission

    for code, permission_codes in ROLE_PERMISSIONS.items():
        name, description = ROLE_NAMES[code]
        role, _ = Role.objects.using(database).update_or_create(
            code=code,
            defaults={
                "name": name,
                "description": description,
                "is_system": True,
            },
        )
        role.permissions.set(
            [permission_records[permission_code] for permission_code in permission_codes]
        )


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_access_roles, migrations.RunPython.noop),
    ]
