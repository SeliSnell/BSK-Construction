import datetime

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.audit.models import AuditLog
from apps.accounts.models import AccessPermission, Role, RoleAssignment
from apps.investor_relations.models import (
    InvestorMilestoneDisclosure,
    InvestorRelationship,
    InvestorRelationshipGrant,
)
from apps.organizations.models import Organization
from apps.projects.models import (
    Development,
    DevelopmentPhase,
    Project,
    ProjectCategory,
    WorkPackage,
)
from apps.projects.models import Milestone
from apps.site_operations.models import SiteReport, SiteReportActivity
from apps.documents.models import Document, DocumentCategory


User = get_user_model()


class InvestorRelationshipTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create_superuser(
            username="relationship-admin",
            password="Strong-Password-2026!",
        )
        self.client.force_authenticate(self.admin)
        self.bsk = Organization.objects.create(name="BSK City", code="bsk-city")
        self.external_org = Organization.objects.create(
            name="External Partner",
            code="external-partner",
        )
        self.account = User.objects.create_user(
            username="investor",
            password="Strong-Password-2026!",
        )
        dev = Development.objects.create(
            organization=self.bsk,
            name="BSK City Development",
            code="bsk-development",
        )
        self.development = dev
        phase = DevelopmentPhase.objects.create(
            development=dev,
            name="Phase 1",
            code="phase-1",
            sequence=1,
        )
        category = ProjectCategory.objects.create(
            organization=self.bsk,
            name="Infrastructure",
            code="infrastructure",
        )
        self.project = Project.objects.create(
            organization=self.bsk,
            development_phase=phase,
            category=category,
            name="Road Project",
            code="road-project",
        )

    def make_relationship(self, **overrides):
        values = {
            "organization": self.bsk,
            "account_user": self.account,
            "name": "Road financing relationship",
            "relationship_type": InvestorRelationship.RelationshipType.PROJECT_FINANCIER,
            "scope": InvestorRelationship.Scope.PROJECT,
            "project": self.project,
            "effective_from": datetime.date(2026, 12, 12),
        }
        values.update(overrides)
        return InvestorRelationship.objects.create(**values)

    def publish_milestone_for_test(self, milestone):
        work_package = WorkPackage.objects.create(
            project=self.project,
            name=f"{milestone.name} package",
            code=f"{milestone.code}-package",
        )
        milestone.work_package = work_package
        milestone.status = Milestone.Status.ACHIEVED
        milestone.achieved_date = milestone.target_date
        milestone.save(update_fields=("work_package", "status", "achieved_date"))
        report = SiteReport.objects.create(
            project=self.project,
            report_date=milestone.achieved_date,
            status=SiteReport.Status.APPROVED,
            submitted_by=self.admin,
            reviewed_by=self.admin,
            reviewed_at=timezone.now(),
        )
        SiteReportActivity.objects.create(
            report=report,
            work_package=work_package,
            description="Reviewed milestone evidence",
        )
        return InvestorMilestoneDisclosure.objects.create(
            milestone=milestone,
            status=InvestorMilestoneDisclosure.Status.PUBLISHED,
            created_by=self.account,
            approved_by=self.admin,
            approved_at=timezone.now(),
            approved_name=milestone.name,
            approved_target_date=milestone.target_date,
            approved_achieved_date=milestone.achieved_date,
            approved_work_package_id=work_package.pk,
        )

    def test_one_account_can_hold_multiple_relationship_types(self):
        project_relationship = self.make_relationship()
        development_relationship = InvestorRelationship.objects.create(
            organization=self.bsk,
            account_user=self.account,
            name="Development investment",
            relationship_type=InvestorRelationship.RelationshipType.DEVELOPMENT_LEVEL,
            scope=InvestorRelationship.Scope.DEVELOPMENT,
            development=self.development,
        )
        property_relationship = InvestorRelationship.objects.create(
            organization=self.bsk,
            account_user=self.account,
            name="Plot interest",
            relationship_type=InvestorRelationship.RelationshipType.PROPERTY_INTEREST,
            scope=InvestorRelationship.Scope.PROPERTY,
            property_reference="Plot X-12",
        )

        relationships = InvestorRelationship.objects.filter(account_user=self.account)
        self.assertEqual(relationships.count(), 3)
        self.assertIn(project_relationship, relationships)
        self.assertIn(development_relationship, relationships)
        self.assertIn(property_relationship, relationships)

    def test_project_scope_requires_matching_project(self):
        relationship = InvestorRelationship(
            organization=self.bsk,
            account_user=self.account,
            name="Invalid project scope",
            relationship_type=InvestorRelationship.RelationshipType.PROJECT_FINANCIER,
            scope=InvestorRelationship.Scope.PROJECT,
        )
        with self.assertRaises(ValidationError):
            relationship.full_clean()

    def test_development_scope_rejects_project_target(self):
        relationship = InvestorRelationship(
            organization=self.bsk,
            account_user=self.account,
            name="Invalid mixed scope",
            relationship_type=InvestorRelationship.RelationshipType.DEVELOPMENT_LEVEL,
            scope=InvestorRelationship.Scope.DEVELOPMENT,
            development=self.development,
            project=self.project,
        )
        with self.assertRaises(ValidationError):
            relationship.full_clean()

    def test_property_scope_requires_neutral_reference(self):
        relationship = InvestorRelationship(
            organization=self.bsk,
            account_user=self.account,
            name="Invalid property scope",
            relationship_type=InvestorRelationship.RelationshipType.PROPERTY_INTEREST,
            scope=InvestorRelationship.Scope.PROPERTY,
        )
        with self.assertRaises(ValidationError):
            relationship.full_clean()

    def test_relationship_supports_optional_external_organization(self):
        relationship = self.make_relationship(
            account_organization=self.external_org,
            name="Company project relationship",
        )
        self.assertEqual(relationship.account_organization, self.external_org)

    def test_active_status_respects_effective_dates(self):
        relationship = self.make_relationship(
            effective_from=datetime.date(2027, 2, 1),
            effective_until=datetime.date(2027, 3, 1),
        )
        self.assertFalse(relationship.is_active_now(datetime.date(2027, 1, 31)))
        self.assertTrue(relationship.is_active_now(datetime.date(2027, 2, 15)))
        self.assertFalse(relationship.is_active_now(datetime.date(2027, 3, 2)))

    def test_revoked_relationship_is_not_active(self):
        relationship = self.make_relationship(status=InvestorRelationship.Status.REVOKED)
        self.assertFalse(relationship.is_active_now())

    def test_explicit_grant_is_unique_per_category(self):
        relationship = self.make_relationship()
        InvestorRelationshipGrant.objects.create(
            relationship=relationship,
            content_category=InvestorRelationshipGrant.ContentCategory.MILESTONES,
        )
        with self.assertRaises(Exception):
            InvestorRelationshipGrant.objects.create(
                relationship=relationship,
                content_category=InvestorRelationshipGrant.ContentCategory.MILESTONES,
            )

    def test_financial_summary_is_separate_from_other_grants(self):
        relationship = self.make_relationship()
        milestone = InvestorRelationshipGrant.objects.create(
            relationship=relationship,
            content_category=InvestorRelationshipGrant.ContentCategory.MILESTONES,
        )
        financial = InvestorRelationshipGrant.objects.create(
            relationship=relationship,
            content_category=InvestorRelationshipGrant.ContentCategory.FINANCIAL_SUMMARIES,
        )
        self.assertNotEqual(milestone.content_category, financial.content_category)

    def test_relationship_api_creates_audit_event(self):
        response = self.client.post(
            "/api/investor-relations/relationships/",
            {
                "organization": str(self.bsk.pk),
                "account_user": str(self.account.pk),
                "name": "API road relationship",
                "relationship_type": "project_financier",
                "scope": "project",
                "project": str(self.project.pk),
                "status": "active",
                "effective_from": "2027-01-01",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        relationship_id = response.data["data"]["id"]
        event = AuditLog.objects.filter(
            entity_type="investor_relations.investorrelationship",
            entity_id=relationship_id,
        ).first()
        self.assertIsNotNone(event)

    def test_relationship_api_rejects_mismatched_project_scope(self):
        response = self.client.post(
            "/api/investor-relations/relationships/",
            {
                "organization": str(self.bsk.pk),
                "account_user": str(self.account.pk),
                "name": "Invalid API relationship",
                "relationship_type": "project_financier",
                "scope": "project",
                "status": "active",
                "effective_from": "2027-01-01",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_grant_api_and_revocation_are_audited(self):
        relationship = self.make_relationship(created_by=self.admin)
        create_response = self.client.post(
            "/api/investor-relations/grants/",
            {
                "relationship": str(relationship.pk),
                "content_category": "milestones",
                "status": "active",
                "effective_from": "2027-01-01",
            },
            format="json",
        )
        self.assertEqual(create_response.status_code, 201)

        grant_id = create_response.data["data"]["id"]
        revoke_response = self.client.patch(
            f"/api/investor-relations/grants/{grant_id}/",
            {"status": "revoked"},
            format="json",
        )
        self.assertEqual(revoke_response.status_code, 200)
        grant = InvestorRelationshipGrant.objects.get(pk=grant_id)
        self.assertEqual(grant.status, InvestorRelationshipGrant.Status.REVOKED)
        self.assertEqual(grant.revoked_by, self.admin)
        self.assertIsNotNone(grant.revoked_at)

    def test_grant_cannot_be_deleted_through_api(self):
        relationship = self.make_relationship(created_by=self.admin)
        grant = InvestorRelationshipGrant.objects.create(
            relationship=relationship,
            content_category=InvestorRelationshipGrant.ContentCategory.DOCUMENTS,
        )
        response = self.client.delete(
            f"/api/investor-relations/grants/{grant.pk}/",
        )
        self.assertEqual(response.status_code, 400)

    def test_investor_access_requires_active_relationship(self):
        relationship = self.make_relationship()
        InvestorRelationshipGrant.objects.create(
            relationship=relationship,
            content_category=InvestorRelationshipGrant.ContentCategory.MILESTONES,
        )
        self.client.force_authenticate(self.account)
        response = self.client.get("/api/investor-relations/access/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["data"]["relationships"]), 1)
        self.assertEqual(len(response.data["data"]["grants"]), 1)

    def test_revoked_relationship_blocks_investor_access(self):
        relationship = self.make_relationship(status=InvestorRelationship.Status.REVOKED)
        InvestorRelationshipGrant.objects.create(
            relationship=relationship,
            content_category=InvestorRelationshipGrant.ContentCategory.MILESTONES,
        )
        self.client.force_authenticate(self.account)
        response = self.client.get("/api/investor-relations/access/")
        self.assertEqual(response.status_code, 403)

    def test_expired_relationship_blocks_investor_access(self):
        relationship = self.make_relationship(
            effective_from=datetime.date(2026, 1, 1),
            effective_until=datetime.date(2026, 1, 31),
        )
        InvestorRelationshipGrant.objects.create(
            relationship=relationship,
            content_category=InvestorRelationshipGrant.ContentCategory.MILESTONES,
        )
        self.client.force_authenticate(self.account)
        response = self.client.get("/api/investor-relations/access/")
        self.assertEqual(response.status_code, 403)

    def test_internal_role_assignment_disqualifies_investor_access(self):
        relationship = self.make_relationship()
        role = Role.objects.create(
            code="test-internal-role",
            name="Test Internal Role",
        )
        RoleAssignment.objects.create(
            user=self.account,
            role=role,
            organization=self.bsk,
        )
        self.client.force_authenticate(self.account)
        response = self.client.get("/api/investor-relations/access/")
        self.assertEqual(response.status_code, 403)

    def test_investor_cannot_access_internal_project_endpoint(self):
        relationship = self.make_relationship()
        self.client.force_authenticate(self.account)
        response = self.client.get(f"/api/projects/{self.project.pk}/")
        self.assertIn(response.status_code, (403, 404))

    def test_relationship_revoke_action_blocks_investor_access_immediately(self):
        relationship = self.make_relationship(created_by=self.admin)
        revoke_response = self.client.post(
            f"/api/investor-relations/relationships/{relationship.pk}/revoke/"
        )
        self.assertEqual(revoke_response.status_code, 200)
        relationship.refresh_from_db()
        self.assertEqual(relationship.status, InvestorRelationship.Status.REVOKED)

        self.client.force_authenticate(self.account)
        access_response = self.client.get("/api/investor-relations/access/")
        self.assertEqual(access_response.status_code, 403)

    def test_investor_project_list_is_relationship_scoped(self):
        relationship = self.make_relationship()
        second_phase = DevelopmentPhase.objects.create(
            development=self.development,
            name="Phase 2",
            code="phase-2",
            sequence=2,
        )
        other_project = Project.objects.create(
            organization=self.bsk,
            development_phase=second_phase,
            category=ProjectCategory.objects.get(code="infrastructure"),
            name="Other Project",
            code="other-project",
        )
        self.client.force_authenticate(self.account)
        response = self.client.get("/api/investor-relations/projects/")
        self.assertEqual(response.status_code, 200)
        project_ids = {row["id"] for row in response.data["data"]}
        self.assertIn(str(self.project.pk), project_ids)
        self.assertNotIn(str(other_project.pk), project_ids)

    def test_investor_development_list_is_relationship_scoped(self):
        self.make_relationship(
            relationship_type=InvestorRelationship.RelationshipType.DEVELOPMENT_LEVEL,
            scope=InvestorRelationship.Scope.DEVELOPMENT,
            project=None,
            development=self.development,
        )
        self.client.force_authenticate(self.account)
        response = self.client.get("/api/investor-relations/developments/")
        self.assertEqual(response.status_code, 200)
        ids = {row["id"] for row in response.data["data"]}
        self.assertIn(str(self.development.pk), ids)

    def test_investor_project_detail_denies_cross_project_id(self):
        self.make_relationship()
        other_project = Project.objects.create(
            organization=self.bsk,
            development_phase=self.project.development_phase,
            category=ProjectCategory.objects.get(code="infrastructure"),
            name="Other Road",
            code="other-road",
        )
        self.client.force_authenticate(self.account)
        response = self.client.get(
            f"/api/investor-relations/projects/{other_project.pk}/"
        )
        self.assertEqual(response.status_code, 403)

    def test_investor_milestone_detail_requires_milestone_grant(self):
        relationship = self.make_relationship()
        milestone = Milestone.objects.create(
            project=self.project,
            name="Drainage section",
            code="drainage-section",
            target_date=datetime.date(2027, 6, 1),
        )
        self.publish_milestone_for_test(milestone)
        self.client.force_authenticate(self.account)
        response = self.client.get(
            f"/api/investor-relations/projects/{self.project.pk}/"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["data"]["milestones"], [])

        InvestorRelationshipGrant.objects.create(
            relationship=relationship,
            content_category=InvestorRelationshipGrant.ContentCategory.MILESTONES,
        )
        response = self.client.get(
            f"/api/investor-relations/projects/{self.project.pk}/"
        )
        self.assertEqual(len(response.data["data"]["milestones"]), 1)

    def test_investor_milestone_export_requires_grant_and_scope(self):
        relationship = self.make_relationship()
        milestone = Milestone.objects.create(
            project=self.project,
            name="Road section",
            code="road-section",
            target_date=datetime.date(2027, 6, 1),
        )
        self.publish_milestone_for_test(milestone)
        self.client.force_authenticate(self.account)
        denied = self.client.get(
            f"/api/investor-relations/projects/{self.project.pk}/milestones/export/"
        )
        self.assertEqual(denied.status_code, 403)

        InvestorRelationshipGrant.objects.create(
            relationship=relationship,
            content_category=InvestorRelationshipGrant.ContentCategory.MILESTONES,
        )
        allowed = self.client.get(
            f"/api/investor-relations/projects/{self.project.pk}/milestones/export/"
        )
        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(allowed["Content-Type"], "text/csv")
        self.assertEqual(len(allowed.content.decode().splitlines()), 2)

    def test_investor_document_list_requires_document_grant(self):
        category = DocumentCategory.objects.create(
            organization=self.bsk,
            name="Investor documents",
            code="investor-documents",
        )
        document = Document.objects.create(
            project=self.project,
            category=category,
            title="Approved project document",
            created_by=self.admin,
        )
        relationship = self.make_relationship()
        self.client.force_authenticate(self.account)
        denied = self.client.get("/api/documents/")
        self.assertIn(denied.status_code, (403, 404))

        InvestorRelationshipGrant.objects.create(
            relationship=relationship,
            content_category=InvestorRelationshipGrant.ContentCategory.DOCUMENTS,
        )
        allowed = self.client.get("/api/documents/")
        self.assertEqual(allowed.status_code, 200)
        ids = {row["id"] for row in allowed.data["data"]["results"]}
        self.assertNotIn(str(document.pk), ids)

    def test_investor_cannot_use_internal_management_reports(self):
        self.make_relationship()
        self.client.force_authenticate(self.account)
        for url in (
            "/api/reports/executive-summary/",
            "/api/reports/project-status/",
        ):
            response = self.client.get(url)
            self.assertIn(response.status_code, (403, 404))

    def test_unrelated_investors_cannot_list_each_others_relationships(self):
        first = self.make_relationship(name="Investor A relationship")
        second_account = User.objects.create_user(
            username="investor-b",
            password="Strong-Password-2026!",
        )
        second_project = Project.objects.create(
            organization=self.bsk,
            development_phase=self.project.development_phase,
            category=ProjectCategory.objects.get(code="infrastructure"),
            name="Investor B Project",
            code="investor-b-project",
        )
        second = InvestorRelationship.objects.create(
            organization=self.bsk,
            account_user=second_account,
            name="Investor B relationship",
            relationship_type=InvestorRelationship.RelationshipType.PROJECT_FINANCIER,
            scope=InvestorRelationship.Scope.PROJECT,
            project=second_project,
        )

        self.client.force_authenticate(self.account)
        first_response = self.client.get("/api/investor-relations/access/")
        first_ids = {row["id"] for row in first_response.data["data"]["relationships"]}
        self.assertIn(str(first.pk), first_ids)
        self.assertNotIn(str(second.pk), first_ids)

        self.client.force_authenticate(second_account)
        second_response = self.client.get("/api/investor-relations/access/")
        second_ids = {row["id"] for row in second_response.data["data"]["relationships"]}
        self.assertIn(str(second.pk), second_ids)
        self.assertNotIn(str(first.pk), second_ids)

    def test_project_investor_cannot_see_unrelated_project_or_development(self):
        self.make_relationship()
        second_phase = DevelopmentPhase.objects.create(
            development=self.development,
            name="Phase 2",
            code="phase-2",
            sequence=2,
        )
        unrelated_project = Project.objects.create(
            organization=self.bsk,
            development_phase=second_phase,
            category=ProjectCategory.objects.get(code="infrastructure"),
            name="Unrelated Project",
            code="unrelated-project",
        )
        self.client.force_authenticate(self.account)

        project_list = self.client.get("/api/investor-relations/projects/")
        project_ids = {row["id"] for row in project_list.data["data"]}
        self.assertIn(str(self.project.pk), project_ids)
        self.assertNotIn(str(unrelated_project.pk), project_ids)

        development_list = self.client.get("/api/investor-relations/developments/")
        self.assertEqual(development_list.status_code, 200)
        self.assertEqual(development_list.data["data"], [])

        detail = self.client.get(
            f"/api/investor-relations/projects/{unrelated_project.pk}/"
        )
        self.assertEqual(detail.status_code, 403)

    def test_same_account_can_hold_project_and_development_relationships_without_scope_leakage(self):
        project_relationship = self.make_relationship(
            name="One project relationship",
        )
        development_relationship = InvestorRelationship.objects.create(
            organization=self.bsk,
            account_user=self.account,
            name="Development relationship",
            relationship_type=InvestorRelationship.RelationshipType.DEVELOPMENT_LEVEL,
            scope=InvestorRelationship.Scope.DEVELOPMENT,
            development=self.development,
            effective_from=datetime.date.today(),
        )
        second_development = Development.objects.create(
            organization=self.bsk,
            name="Other Development",
            code="combined-other-development",
        )
        second_phase = DevelopmentPhase.objects.create(
            development=second_development,
            name="Other Phase",
            code="combined-other-phase",
            sequence=1,
        )
        other_project = Project.objects.create(
            organization=self.bsk,
            development_phase=second_phase,
            category=ProjectCategory.objects.get(code="infrastructure"),
            name="Other Development Project",
            code="combined-other-project",
        )

        self.client.force_authenticate(self.account)
        development_ids = {
            row["id"]
            for row in self.client.get(
                "/api/investor-relations/developments/"
            ).data["data"]
        }
        self.assertIn(str(self.development.pk), development_ids)
        self.assertNotIn(str(second_development.pk), development_ids)

        project_ids = {
            row["id"]
            for row in self.client.get(
                "/api/investor-relations/projects/"
            ).data["data"]
        }
        self.assertIn(str(self.project.pk), project_ids)
        self.assertNotIn(str(other_project.pk), project_ids)

        direct_detail = self.client.get(
            f"/api/investor-relations/projects/{other_project.pk}/"
        )
        self.assertIn(direct_detail.status_code, (403, 404))
        self.assertTrue(project_relationship.pk)
        self.assertTrue(development_relationship.pk)

    def test_development_investor_sees_only_development_projects(self):
        DevelopmentRelationship = InvestorRelationship.objects.create(
            organization=self.bsk,
            account_user=self.account,
            name="Development relationship",
            relationship_type=InvestorRelationship.RelationshipType.DEVELOPMENT_LEVEL,
            scope=InvestorRelationship.Scope.DEVELOPMENT,
            development=self.development,
        )
        other_development = Development.objects.create(
            organization=self.bsk,
            name="Other Development",
            code="other-development",
        )
        other_phase = DevelopmentPhase.objects.create(
            development=other_development,
            name="Other Phase",
            code="other-phase",
            sequence=1,
        )
        other_project = Project.objects.create(
            organization=self.bsk,
            development_phase=other_phase,
            category=ProjectCategory.objects.get(code="infrastructure"),
            name="Other Development Project",
            code="other-development-project",
        )

        self.client.force_authenticate(self.account)
        development_list = self.client.get("/api/investor-relations/developments/")
        development_ids = {row["id"] for row in development_list.data["data"]}
        self.assertIn(str(self.development.pk), development_ids)
        self.assertNotIn(str(other_development.pk), development_ids)

        project_list = self.client.get("/api/investor-relations/projects/")
        project_ids = {row["id"] for row in project_list.data["data"]}
        self.assertIn(str(self.project.pk), project_ids)
        self.assertNotIn(str(other_project.pk), project_ids)

    def test_document_grant_alone_does_not_publish_internal_documents(self):
        relationship = self.make_relationship()
        category = DocumentCategory.objects.create(
            organization=self.bsk,
            name="Authorized documents",
            code="authorized-documents",
        )
        authorized = Document.objects.create(
            project=self.project,
            category=category,
            title="Authorized road document",
            created_by=self.admin,
        )
        other_project = Project.objects.create(
            organization=self.bsk,
            development_phase=self.project.development_phase,
            category=ProjectCategory.objects.get(code="infrastructure"),
            name="Private Project",
            code="private-project",
        )
        private = Document.objects.create(
            project=other_project,
            category=category,
            title="Private project document",
            created_by=self.admin,
        )
        InvestorRelationshipGrant.objects.create(
            relationship=relationship,
            content_category=InvestorRelationshipGrant.ContentCategory.DOCUMENTS,
        )

        self.client.force_authenticate(self.account)
        authorized_detail = self.client.get(
            f"/api/documents/{authorized.pk}/"
        )
        self.assertIn(authorized_detail.status_code, (403, 404))

        private_detail = self.client.get(
            f"/api/documents/{private.pk}/"
        )
        self.assertIn(private_detail.status_code, (403, 404))

        private_download = self.client.get(
            f"/api/documents/{private.pk}/versions/missing/download/"
        )
        self.assertIn(private_download.status_code, (403, 404))

    def test_revoked_content_grant_removes_category_immediately(self):
        relationship = self.make_relationship()
        grant = InvestorRelationshipGrant.objects.create(
            relationship=relationship,
            content_category=InvestorRelationshipGrant.ContentCategory.MILESTONES,
        )
        milestone = Milestone.objects.create(
            project=self.project,
            name="Revocation milestone",
            code="revocation-milestone",
            target_date=datetime.date(2027, 7, 1),
        )
        self.publish_milestone_for_test(milestone)
        self.client.force_authenticate(self.account)
        before = self.client.get(
            f"/api/investor-relations/projects/{self.project.pk}/"
        )
        self.assertEqual(len(before.data["data"]["milestones"]), 1)

        grant.status = InvestorRelationshipGrant.Status.REVOKED
        grant.revoked_by = self.admin
        grant.save(update_fields=("status", "revoked_by", "updated_at"))

        after = self.client.get(
            f"/api/investor-relations/projects/{self.project.pk}/"
        )
        self.assertEqual(after.status_code, 200)
        self.assertEqual(after.data["data"]["milestones"], [])

        export = self.client.get(
            f"/api/investor-relations/projects/{self.project.pk}/milestones/export/"
        )
        self.assertEqual(export.status_code, 403)

    def test_relationship_revocation_revokes_project_export_and_detail(self):
        relationship = self.make_relationship()
        InvestorRelationshipGrant.objects.create(
            relationship=relationship,
            content_category=InvestorRelationshipGrant.ContentCategory.MILESTONES,
        )
        self.client.force_authenticate(self.account)

        allowed_detail = self.client.get(
            f"/api/investor-relations/projects/{self.project.pk}/"
        )
        self.assertEqual(allowed_detail.status_code, 200)

        relationship.status = InvestorRelationship.Status.REVOKED
        relationship.save(update_fields=("status", "updated_at"))

        denied_detail = self.client.get(
            f"/api/investor-relations/projects/{self.project.pk}/"
        )
        self.assertEqual(denied_detail.status_code, 403)

        denied_export = self.client.get(
            f"/api/investor-relations/projects/{self.project.pk}/milestones/export/"
        )
        self.assertEqual(denied_export.status_code, 403)
