from io import StringIO

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.organizations.models import Organization
from apps.projects.models import Project, Site
from apps.procurement.models import MaterialRequest
from apps.site_operations.models import (
    AttendanceRecord,
    EquipmentCustody,
    EquipmentUsage,
    MaterialConsumption,
    SiteObservation,
    SiteReport,
    WorkforceDeployment,
)


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }
)
class EvolutionDemoSeedTests(TestCase):
    def run_seed(self):
        call_command("seed_demo", stdout=StringIO())

    def test_seed_demo_provides_site_linked_and_legacy_field_records_idempotently(self):
        self.run_seed()

        organization = Organization.objects.get(code="bsk-city-demo")
        project = Project.objects.get(code="DEMO-RD-001", organization=organization)
        north_site = Site.objects.get(project=project, code="north-yard")
        south_site = Site.objects.get(project=project, code="south-yard")
        self.assertEqual(Site.objects.filter(code="north-yard").count(), 4)

        north_report = SiteReport.objects.get(
            project=project,
            site=north_site,
            report_type=SiteReport.ReportType.DAILY,
            report_date=timezone.localdate(),
        )
        south_report = SiteReport.objects.get(
            project=project,
            site=south_site,
            report_type=SiteReport.ReportType.DAILY,
            report_date=north_report.report_date,
        )
        self.assertEqual(north_report.status, SiteReport.Status.APPROVED)
        self.assertEqual(south_report.status, SiteReport.Status.DRAFT)
        self.assertTrue(SiteReport.objects.filter(
            project__organization=organization,
            site__isnull=True,
            work_summary__contains="Synthetic legacy report",
        ).exists())

        self.assertTrue(north_report.activities.exists())
        self.assertTrue(north_report.observations.exists())
        self.assertTrue(north_report.equipment_usage_records.exists())
        self.assertTrue(north_report.workforce_deployments.exists())
        self.assertTrue(north_report.attendance_records.exists())
        self.assertTrue(north_report.material_consumption_records.exists())

        worker_deployment = WorkforceDeployment.objects.get(report=north_report)
        self.assertEqual(worker_deployment.site, north_site)
        self.assertEqual(
            AttendanceRecord.objects.get(report=north_report).deployment.site,
            north_site,
        )
        self.assertEqual(
            EquipmentUsage.objects.get(report=north_report).usage_date,
            north_report.report_date,
        )
        consumption = MaterialConsumption.objects.get(report=north_report)
        allocation = consumption.allocation
        self.assertEqual(consumption.site, north_site)
        self.assertEqual(allocation.site, north_site)
        self.assertEqual(allocation.destination_location.site, north_site)
        self.assertTrue(MaterialRequest.objects.filter(
            project=project,
            site=north_site,
            purpose="Synthetic road materials request awaiting procurement review.",
        ).exists())
        self.assertTrue(EquipmentCustody.objects.filter(
            project=project,
            site=north_site,
            equipment_identifier="DEMO-GEN-001",
            returned_at__isnull=True,
        ).exists())

        remaining_quantity = allocation.remaining_quantity
        self.run_seed()

        self.assertEqual(Site.objects.filter(project=project).count(), 2)
        self.assertEqual(
            SiteReport.objects.filter(
                project=project,
                report_type=SiteReport.ReportType.DAILY,
                report_date=north_report.report_date,
            ).count(),
            2,
        )
        self.assertEqual(
            SiteReport.objects.filter(
                project=project,
                site=north_site,
                report_date=north_report.report_date,
            ).count(),
            1,
        )
        self.assertEqual(
            SiteObservation.objects.filter(report=north_report).count(),
            1,
        )
        allocation.refresh_from_db()
        self.assertEqual(allocation.remaining_quantity, remaining_quantity)

