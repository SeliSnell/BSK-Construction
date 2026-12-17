import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models
import uuid


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("organizations", "0001_initial"),
        ("projects", "0009_task_planned_quantity_workpackage_weight"),
    ]

    operations = [
        migrations.CreateModel(
            name="InvestorRelationship",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("name", models.CharField(max_length=200)),
                ("relationship_type", models.CharField(choices=[("development_level", "Development-level relationship"), ("project_financier", "Project financier"), ("property_interest", "Property/plot interest"), ("development_partner", "Development partner")], max_length=30)),
                ("scope", models.CharField(choices=[("development", "Development"), ("project", "Project"), ("property", "Property/plot")], max_length=20)),
                ("property_reference", models.CharField(blank=True, help_text="Neutral property/plot reference until a property model is available.", max_length=255)),
                ("status", models.CharField(choices=[("active", "Active"), ("suspended", "Suspended"), ("revoked", "Revoked")], default="active", max_length=20)),
                ("effective_from", models.DateField(default=django.utils.timezone.localdate)),
                ("effective_until", models.DateField(blank=True, null=True)),
                ("notes", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("account_organization", models.ForeignKey(blank=True, help_text="Optional organization represented by the account.", null=True, on_delete=django.db.models.deletion.PROTECT, related_name="organization_investor_relationships", to="organizations.organization")),
                ("account_user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="investor_relationships", to=settings.AUTH_USER_MODEL)),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="created_investor_relationships", to=settings.AUTH_USER_MODEL)),
                ("development", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="investor_relationships", to="projects.development")),
                ("organization", models.ForeignKey(help_text="The BSK organization administering the relationship.", on_delete=django.db.models.deletion.PROTECT, related_name="investor_relationships", to="organizations.organization")),
                ("project", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="investor_relationships", to="projects.project")),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="updated_investor_relationships", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ("organization__name", "name")},
        ),
        migrations.CreateModel(
            name="InvestorRelationshipGrant",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("content_category", models.CharField(choices=[("approved_updates", "Approved updates"), ("milestones", "Approved milestones"), ("announcements", "Announcements"), ("documents", "Authorized documents"), ("financial_summaries", "Authorized financial summaries")], max_length=30)),
                ("status", models.CharField(choices=[("active", "Active"), ("revoked", "Revoked")], default="active", max_length=20)),
                ("effective_from", models.DateField(default=django.utils.timezone.localdate)),
                ("effective_until", models.DateField(blank=True, null=True)),
                ("revoked_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("granted_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="granted_investor_relationship_grants", to=settings.AUTH_USER_MODEL)),
                ("relationship", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="grants", to="investor_relations.investorrelationship")),
                ("revoked_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="revoked_investor_relationship_grants", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ("relationship__name", "content_category")},
        ),
        migrations.AddConstraint(
            model_name="investorrelationship",
            constraint=models.CheckConstraint(condition=models.Q(("effective_until__gte", models.F("effective_from"))) | models.Q(("effective_until__isnull", True)), name="investor_relationship_effective_range"),
        ),
        migrations.AddConstraint(
            model_name="investorrelationshipgrant",
            constraint=models.UniqueConstraint(fields=("relationship", "content_category"), name="unique_relationship_content_grant"),
        ),
        migrations.AddConstraint(
            model_name="investorrelationshipgrant",
            constraint=models.CheckConstraint(condition=models.Q(("effective_until__gte", models.F("effective_from"))) | models.Q(("effective_until__isnull", True)), name="investor_grant_effective_range"),
        ),
    ]
