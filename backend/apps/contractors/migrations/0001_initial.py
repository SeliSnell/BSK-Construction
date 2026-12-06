import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("projects", "0007_contractor_projectcontractor_projectteammember_and_more"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Contract",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    "contract_number",
                    models.CharField(
                        help_text="Official contract reference number.",
                        max_length=100,
                    ),
                ),
                (
                    "contract_type",
                    models.CharField(
                        choices=[
                            ("lump_sum", "Lump sum"),
                            ("unit_price", "Unit price"),
                            ("cost_plus", "Cost plus"),
                            ("time_and_materials", "Time and materials"),
                            ("framework", "Framework"),
                            ("other", "Other"),
                        ],
                        default="lump_sum",
                        max_length=30,
                    ),
                ),
                ("description", models.TextField(blank=True)),
                (
                    "value",
                    models.DecimalField(
                        decimal_places=2,
                        help_text="Agreed contract value in GHS.",
                        max_digits=18,
                    ),
                ),
                ("start_date", models.DateField(blank=True, null=True)),
                ("end_date", models.DateField(blank=True, null=True)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("draft", "Draft"),
                            ("active", "Active"),
                            ("suspended", "Suspended"),
                            ("completed", "Completed"),
                            ("terminated", "Terminated"),
                            ("closed", "Closed"),
                        ],
                        default="draft",
                        max_length=20,
                    ),
                ),
                ("notes", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "assignment",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="contracts",
                        to="projects.projectcontractor",
                    ),
                ),
            ],
            options={
                "ordering": ("-created_at", "contract_number"),
            },
        ),
        migrations.CreateModel(
            name="ContractorProgressSubmission",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("period_start", models.DateField()),
                ("period_end", models.DateField()),
                (
                    "completion_percent",
                    models.DecimalField(
                        decimal_places=2,
                        help_text="Claimed completion percentage for this period (0–100).",
                        max_digits=5,
                    ),
                ),
                (
                    "description",
                    models.TextField(
                        blank=True,
                        help_text="Narrative description of work completed during the period.",
                    ),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("draft", "Draft"),
                            ("submitted", "Submitted"),
                            ("approved", "Approved"),
                            ("returned", "Returned"),
                        ],
                        default="draft",
                        max_length=20,
                    ),
                ),
                ("submitted_at", models.DateTimeField(blank=True, null=True)),
                ("reviewed_at", models.DateTimeField(blank=True, null=True)),
                ("reviewer_comment", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "contract",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="progress_submissions",
                        to="contractors.contract",
                    ),
                ),
                (
                    "submitted_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="contractor_submissions_submitted",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "reviewed_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=models.SET_NULL,
                        related_name="contractor_submissions_reviewed",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "ordering": ("-period_end", "-period_start"),
            },
        ),
        migrations.AddConstraint(
            model_name="contract",
            constraint=models.UniqueConstraint(
                fields=("assignment", "contract_number"),
                name="unique_contract_number_per_assignment",
            ),
        ),
        migrations.AddConstraint(
            model_name="contract",
            constraint=models.CheckConstraint(
                condition=(
                    models.Q(end_date__isnull=True)
                    | models.Q(start_date__isnull=True)
                    | models.Q(end_date__gte=models.F("start_date"))
                ),
                name="contract_end_not_before_start",
            ),
        ),
        migrations.AddConstraint(
            model_name="contract",
            constraint=models.CheckConstraint(
                condition=models.Q(value__gte=0),
                name="contract_value_not_negative",
            ),
        ),
        migrations.AddConstraint(
            model_name="contractorprogresssubmission",
            constraint=models.UniqueConstraint(
                fields=("contract", "period_start", "period_end"),
                name="unique_progress_submission_per_period",
            ),
        ),
        migrations.AddConstraint(
            model_name="contractorprogresssubmission",
            constraint=models.CheckConstraint(
                condition=models.Q(period_end__gte=models.F("period_start")),
                name="submission_period_end_not_before_start",
            ),
        ),
        migrations.AddConstraint(
            model_name="contractorprogresssubmission",
            constraint=models.CheckConstraint(
                condition=(
                    models.Q(completion_percent__gte=0)
                    & models.Q(completion_percent__lte=100)
                ),
                name="submission_completion_percent_valid",
            ),
        ),
    ]
