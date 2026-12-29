from django.db import migrations


def assign_executive_approvers(apps, schema_editor):
    RoleAssignment = apps.get_model("accounts", "RoleAssignment")
    InvestorUpdateApproverAssignment = apps.get_model(
        "investor_relations",
        "InvestorUpdateApproverAssignment",
    )
    database = schema_editor.connection.alias
    assignments = RoleAssignment.objects.using(database).filter(
        role__code="executive-management",
        organization__is_active=True,
        role__is_active=True,
        project_id__isnull=True,
    ).select_related("organization", "assigned_by")
    for assignment in assignments:
        InvestorUpdateApproverAssignment.objects.using(database).update_or_create(
            organization_id=assignment.organization_id,
            user_id=assignment.user_id,
            project__isnull=True,
            development__isnull=True,
            defaults={
                "is_active": True,
                "assigned_by_id": assignment.assigned_by_id,
            },
        )


def remove_executive_approvers(apps, schema_editor):
    InvestorUpdateApproverAssignment = apps.get_model(
        "investor_relations",
        "InvestorUpdateApproverAssignment",
    )
    database = schema_editor.connection.alias
    InvestorUpdateApproverAssignment.objects.using(database).filter(
        project__isnull=True,
        development__isnull=True,
        organization__role_assignments__role__code="executive-management",
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("investor_relations", "0009_investorupdate_content_type"),
        ("accounts", "0014_investor_update_drafting"),
    ]

    operations = [
        migrations.RunPython(assign_executive_approvers, remove_executive_approvers),
    ]
