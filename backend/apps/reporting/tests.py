from io import BytesIO, StringIO
from zipfile import ZipFile

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.organizations.models import Organization
from apps.projects.models import Project


class ReportingAPITests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())
        cls.organization = Organization.objects.get(code="bsk-city-demo")
        cls.users = {
            username: get_user_model().objects.get(username=username)
            for username in (
                "demo.executive",
                "demo.manager",
                "demo.engineer",
                "demo.procurement",
                "demo.finance",
            )
        }
        cls.project = Project.objects.get(code="DEMO-RD-001")

    def setUp(self):
        self.client = APIClient()

    def authenticate(self, username="demo.executive"):
        self.client.force_authenticate(self.users[username])

    def test_executive_summary_returns_scoped_synthetic_dashboard_data(self):
        self.authenticate()

        response = self.client.get("/api/reports/executive-summary/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data["data"]
        self.assertTrue(data["contains_synthetic_demo_data"])
        self.assertIn("Synthetic demo data", data["data_notice"])
        self.assertEqual(data["projects"]["total"], 4)
        self.assertEqual(len(data["finance"]["expenditure_trend"]), 6)

    def test_each_management_report_returns_the_standard_envelope(self):
        self.authenticate()

        for report_type in ("project-status", "procurement", "finance", "risk", "delay"):
            with self.subTest(report_type=report_type):
                response = self.client.get(f"/api/reports/{report_type}/")
                self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
                self.assertIn("data", response.data)
                data = response.data["data"]
                self.assertEqual(data["report_type"], report_type)
                self.assertTrue(data["contains_synthetic_demo_data"])
                if report_type == "procurement":
                    self.assertTrue(data["rows"]["purchase_orders"])
                else:
                    self.assertTrue(data["rows"])

    def test_report_permissions_limit_roles_and_underlying_report_domains(self):
        self.authenticate("demo.engineer")
        self.assertEqual(
            self.client.get("/api/reports/project-status/").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get("/api/reports/filter-options/?report_type=finance").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.authenticate("demo.finance")
        finance_response = self.client.get("/api/reports/finance/")
        self.assertEqual(finance_response.status_code, status.HTTP_200_OK)
        self.assertTrue(finance_response.data["data"]["rows"])
        procurement_response = self.client.get("/api/reports/procurement/")
        self.assertEqual(procurement_response.status_code, status.HTTP_200_OK)
        self.assertEqual(procurement_response.data["data"]["rows"]["purchase_orders"], [])

        options = self.client.get(
            "/api/reports/filter-options/?report_type=procurement",
        )
        self.assertEqual(options.status_code, status.HTTP_200_OK)
        self.assertEqual(options.data["data"]["projects"], [])

    def test_project_filter_narrows_results_and_is_echoed(self):
        self.authenticate()

        response = self.client.get(
            "/api/reports/project-status/",
            {"project": str(self.project.pk)},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        data = response.data["data"]
        self.assertEqual(data["filters"]["project"], str(self.project.pk))
        self.assertEqual(len(data["rows"]), 1)
        self.assertEqual(data["rows"][0]["project_code"], self.project.code)

    def test_filter_options_return_choices_only_with_report_permission(self):
        self.authenticate()

        for report_type in ("project-status", "procurement", "finance", "risk", "delay"):
            with self.subTest(report_type=report_type):
                response = self.client.get(
                    "/api/reports/filter-options/",
                    {"report_type": report_type},
                )
                self.assertEqual(response.status_code, status.HTTP_200_OK)
                options = response.data["data"]
                self.assertTrue(options["projects"])
                self.assertTrue(options["phases"])
                self.assertTrue(options["statuses"])

        invalid = self.client.get(
            "/api/reports/filter-options/?report_type=unknown",
        )
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)

    def test_invalid_filter_values_are_rejected(self):
        self.authenticate()

        for params in (
            {"project": "not-a-uuid"},
            {"status": "not-a-supported-status"},
            {"date_from": "2026-13-40"},
            {"date_from": "2026-12-02", "date_to": "2026-12-01"},
        ):
            with self.subTest(params=params):
                response = self.client.get("/api/reports/project-status/", params)
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_exports_include_correct_headers_and_synthetic_notice(self):
        self.authenticate()

        for report_type in ("executive-summary", "project-status", "procurement", "finance", "risk", "delay"):
            for file_format, content_type in (
                ("pdf", "application/pdf"),
                ("xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
            ):
                with self.subTest(report_type=report_type, file_format=file_format):
                    response = self.client.get(
                        f"/api/reports/{report_type}/?format={file_format}",
                    )
                    self.assertEqual(response.status_code, status.HTTP_200_OK)
                    self.assertEqual(response["Content-Type"], content_type)
                    self.assertIn("synthetic_demo_", response["Content-Disposition"])
                    self.assertEqual(response["X-Content-Type-Options"], "nosniff")
                    self.assertIn("private", response["Cache-Control"])
                    if file_format == "pdf":
                        self.assertTrue(response.content.startswith(b"%PDF-"))
                        self.assertIn(b"SYNTHETIC DEMO DATA", response.content)
                    else:
                        with ZipFile(BytesIO(response.content)) as archive:
                            workbook_xml = archive.read("xl/workbook.xml")
                            sheet_xml = b"".join(
                                archive.read(path)
                                for path in archive.namelist()
                                if path.startswith("xl/worksheets/sheet") and path.endswith(".xml")
                            )
                        self.assertIn(b"Data Notice", workbook_xml)
                        self.assertIn(b"Filters", workbook_xml)
                        self.assertIn(b"SYNTHETIC DEMO DATA", sheet_xml)

    def test_unknown_report_and_unsupported_export_format_are_rejected(self):
        self.authenticate()

        unknown = self.client.get("/api/reports/unknown/")
        self.assertEqual(unknown.status_code, status.HTTP_404_NOT_FOUND)
        unsupported = self.client.get("/api/reports/finance/?format=csv")
        self.assertEqual(unsupported.status_code, status.HTTP_400_BAD_REQUEST)

    def test_unauthenticated_report_requests_are_rejected(self):
        self.assertEqual(
            self.client.get("/api/reports/executive-summary/").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.get("/api/reports/project-status/").status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
