import datetime

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import AccessPermission, Role, RoleAssignment
from apps.audit.models import AuditAction, AuditLog
from apps.documents.models import Document, DocumentCategory
from apps.documents.services import create_document_version
from apps.investor_relations.admin import InvestorRelationshipGrantInlineForm
from apps.investor_relations.access import active_grants_for_user
from apps.investor_relations.models import (
    InvestorAudienceGroup,
    InvestorDocumentDisclosure,
    InvestorMilestoneDisclosure,
    InvestorRelationship,
    InvestorRelationshipGrant,
    InvestorUpdate,
    InvestorUpdateApproverAssignment,
    InvestorUpdateNotification,
)
from apps.organizations.models import Organization
from apps.projects.models import (
    Development,
    DevelopmentPhase,
    Milestone,
    Project,
    ProjectCategory,
    Task,
    WorkPackage,
)
from apps.site_operations.models import SiteReport, SiteReportActivity


User = get_user_model()


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    },
)
class InvestorUpdateWorkflowTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.manager = User.objects.create_user(
            username="update-manager",
            password="Strong-Password-2026!",
        )
        self.approver = User.objects.create_user(
            username="update-approver",
            password="Strong-Password-2026!",
        )
        self.investor = User.objects.create_user(
            username="update-investor",
            password="Strong-Password-2026!",
        )
        self.other_investor = User.objects.create_user(
            username="other-investor",
            password="Strong-Password-2026!",
        )
        self.organization = Organization.objects.create(
            name="BSK City",
            code="bsk-city-updates",
        )
        self.view_permission = AccessPermission.objects.get(
            code="investor-relations-view",
        )
        self.manage_permission = AccessPermission.objects.get(
            code="investor-relations-manage",
        )
        manager_role = Role.objects.create(
            code="investor-update-manager",
            name="Investor Update Manager",
        )
        manager_role.permissions.add(self.view_permission, self.manage_permission)
        approver_role = Role.objects.create(
            code="investor-update-approver",
            name="Investor Update Internal Approver",
        )
        RoleAssignment.objects.create(
            user=self.manager,
            role=manager_role,
            organization=self.organization,
        )
        RoleAssignment.objects.create(
            user=self.approver,
            role=approver_role,
            organization=self.organization,
        )
        self.development = Development.objects.create(
            organization=self.organization,
            name="BSK City Development",
            code="bsk-city-development",
        )
        self.phase = DevelopmentPhase.objects.create(
            development=self.development,
            name="Phase 1",
            code="phase-1-updates",
            sequence=1,
        )
        category = ProjectCategory.objects.create(
            organization=self.organization,
            name="Infrastructure",
            code="infrastructure-updates",
        )
        self.project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=category,
            name="Road Project",
            code="road-project-updates",
        )
        self.relationship = self.make_relationship(self.investor, "Road financier")
        self.other_relationship = self.make_relationship(
            self.other_investor,
            "Other road financier",
        )
        self.grant_updates(self.relationship)
        self.grant_updates(self.other_relationship)
        InvestorUpdateApproverAssignment.objects.create(
            organization=self.organization,
            user=self.approver,
            development=self.development,
            assigned_by=self.manager,
        )
        self.client.force_authenticate(self.manager)

    def make_relationship(self, account, name, **overrides):
        values = {
            "organization": self.organization,
            "account_user": account,
            "name": name,
            "relationship_type": InvestorRelationship.RelationshipType.PROJECT_FINANCIER,
            "scope": InvestorRelationship.Scope.PROJECT,
            "project": self.project,
            "effective_from": datetime.date.today(),
        }
        values.update(overrides)
        return InvestorRelationship.objects.create(**values)

    def grant_updates(self, relationship):
        return InvestorRelationshipGrant.objects.create(
            relationship=relationship,
            content_category=InvestorRelationshipGrant.ContentCategory.APPROVED_UPDATES,
        )

    def grant_announcements(self, relationship):
        return InvestorRelationshipGrant.objects.create(
            relationship=relationship,
            content_category=InvestorRelationshipGrant.ContentCategory.ANNOUNCEMENTS,
        )

    def create_update(self, **overrides):
        values = {
            "organization": str(self.organization.pk),
            "project": str(self.project.pk),
            "title": "Road works update",
            "body": "Drainage activity is progressing in the northern section.",
            "audience_relationships": [str(self.relationship.pk)],
        }
        values.update(overrides)
        response = self.client.post(
            "/api/investor-relations/management/updates/",
            values,
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        return response.data["data"]

    def submit(self, update_id):
        return self.client.post(
            f"/api/investor-relations/management/updates/{update_id}/submit/",
            {},
            format="json",
        )

    def review(self, update_id, decision="approved", comment=""):
        return self.client.post(
            f"/api/investor-relations/management/updates/{update_id}/review/",
            {"decision": decision, "comment": comment},
            format="json",
        )

    def publish(self, update_id):
        return self.client.post(
            f"/api/investor-relations/management/updates/{update_id}/publish/",
            {},
            format="json",
        )

    def publish_update(self, update_id):
        submitted = self.submit(update_id)
        self.assertEqual(submitted.status_code, 200, submitted.data)
        self.client.force_authenticate(self.approver)
        reviewed = self.review(update_id)
        self.assertEqual(reviewed.status_code, 200, reviewed.data)
        published = self.publish(update_id)
        self.assertEqual(published.status_code, 200, published.data)
        self.client.force_authenticate(self.manager)
        return published.data["data"]

    def test_published_update_requires_separate_scoped_approval_and_is_audited(self):
        update_data = self.create_update()
        submitted = self.submit(update_data["id"])
        self.assertEqual(submitted.status_code, 200)
        self.assertEqual(
            submitted.data["data"]["status"],
            InvestorUpdate.Status.SUBMITTED,
        )

        self.assertEqual(self.review(update_data["id"]).status_code, 403)
        self.client.force_authenticate(self.approver)
        reviewed = self.review(update_data["id"])
        self.assertEqual(reviewed.status_code, 200)
        self.assertEqual(
            reviewed.data["data"]["status"],
            InvestorUpdate.Status.APPROVED,
        )
        published = self.publish(update_data["id"])
        self.assertEqual(published.status_code, 200)
        self.assertEqual(
            published.data["data"]["status"],
            InvestorUpdate.Status.PUBLISHED,
        )

        update = InvestorUpdate.objects.get(pk=update_data["id"])
        self.assertEqual(update.reviewed_by, self.approver)
        self.assertEqual(update.published_by, self.approver)
        self.assertEqual(
            list(update.published_recipients.values_list("pk", flat=True)),
            [self.relationship.pk],
        )
        self.assertTrue(
            AuditLog.objects.filter(
                entity_type="investor_relations.investorupdate",
                entity_id=str(update.pk),
                action=AuditAction.APPROVAL,
            ).exists()
        )

        self.client.force_authenticate(self.investor)
        visible = self.client.get("/api/investor-relations/updates/")
        self.assertEqual(visible.status_code, 200)
        self.assertEqual(
            [item["id"] for item in visible.data["data"]],
            [str(update.pk)],
        )
        notifications = self.client.get("/api/investor-relations/notifications/")
        self.assertEqual(notifications.status_code, 200)
        self.assertEqual(
            notifications.data["data"][0]["notification_type"],
            InvestorUpdateNotification.Type.PUBLISHED,
        )
        read_response = self.client.post(
            f"/api/investor-relations/notifications/{notifications.data['data'][0]['id']}/read/",
            {},
            format="json",
        )
        self.assertEqual(read_response.status_code, 200)
        self.assertIsNotNone(read_response.data["data"]["read_at"])

    def test_announcement_uses_its_own_grant_feed_and_notification_scope(self):
        ordinary_update = self.create_update(title="Routine progress update")
        update_grant = self.relationship.grants.get(
            content_category=InvestorRelationshipGrant.ContentCategory.APPROVED_UPDATES,
        )
        update_grant.status = InvestorRelationshipGrant.Status.REVOKED
        update_grant.save(update_fields=("status", "updated_at"))
        self.grant_announcements(self.relationship)
        group_response = self.client.post(
            "/api/investor-relations/management/audience-groups/",
            {
                "organization": str(self.organization.pk),
                "name": "Announcement recipients",
                "relationships": [str(self.relationship.pk)],
            },
            format="json",
        )
        self.assertEqual(group_response.status_code, 201, group_response.data)

        announcement = self.create_update(
            content_type=InvestorUpdate.ContentType.ANNOUNCEMENT,
            audience_relationships=[],
            audience_groups=[group_response.data["data"]["id"]],
        )
        published = self.publish_update(announcement["id"])
        self.assertEqual(
            published["content_type"],
            InvestorUpdate.ContentType.ANNOUNCEMENT,
        )
        management_announcements = self.client.get(
            "/api/investor-relations/management/updates/?content_type=announcement",
        )
        self.assertEqual(management_announcements.status_code, 200)
        self.assertEqual(
            [item["id"] for item in management_announcements.data["data"]["results"]],
            [announcement["id"]],
        )
        self.assertEqual(
            ordinary_update["content_type"],
            InvestorUpdate.ContentType.UPDATE,
        )

        self.client.force_authenticate(self.investor)
        updates = self.client.get("/api/investor-relations/updates/")
        announcements = self.client.get("/api/investor-relations/announcements/")
        self.assertEqual(updates.status_code, 200)
        self.assertEqual(updates.data["data"], [])
        self.assertEqual(announcements.status_code, 200)
        self.assertEqual(
            [item["id"] for item in announcements.data["data"]],
            [announcement["id"]],
        )
        detail = self.client.get(
            f"/api/investor-relations/announcements/{announcement['id']}/",
        )
        self.assertEqual(detail.status_code, 200)
        notifications = self.client.get("/api/investor-relations/notifications/")
        self.assertEqual(
            notifications.data["data"][0]["message"],
            "A new announcement is available.",
        )

        self.client.force_authenticate(self.manager)
        revision_response = self.client.post(
            f"/api/investor-relations/management/updates/{announcement['id']}/revise/",
            {"reason": "Clarify the work area referenced."},
            format="json",
        )
        self.assertEqual(revision_response.status_code, 201, revision_response.data)
        revision = revision_response.data["data"]
        self.assertEqual(
            revision["content_type"],
            InvestorUpdate.ContentType.ANNOUNCEMENT,
        )
        changed_type = self.client.patch(
            f"/api/investor-relations/management/updates/{revision['id']}/",
            {"content_type": InvestorUpdate.ContentType.UPDATE},
            format="json",
        )
        self.assertEqual(changed_type.status_code, 400)

        self.client.force_authenticate(self.other_investor)
        self.assertEqual(
            self.client.get("/api/investor-relations/announcements/").data["data"],
            [],
        )
        self.assertEqual(
            self.client.get("/api/investor-relations/notifications/").data["data"],
            [],
        )

    def test_announcement_cannot_use_an_approved_update_only_grant(self):
        announcement = self.create_update(
            content_type=InvestorUpdate.ContentType.ANNOUNCEMENT,
            audience_relationships=[str(self.other_relationship.pk)],
        )
        submitted = self.submit(announcement["id"])
        self.assertEqual(submitted.status_code, 400)
        self.assertIn(
            "announcement grant",
            str(submitted.data).lower(),
        )

    def test_project_scoped_approver_cannot_approve_another_project(self):
        other_project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.project.category,
            name="Other Road",
            code="other-road-updates",
        )
        other_relationship = self.make_relationship(
            User.objects.create_user(
                username="other-project-investor",
                password="Strong-Password-2026!",
            ),
            "Other project financier",
            project=other_project,
        )
        self.grant_updates(other_relationship)
        update_data = self.create_update(
            project=str(other_project.pk),
            audience_relationships=[str(other_relationship.pk)],
        )
        self.assertEqual(self.submit(update_data["id"]).status_code, 200)

        assignment = InvestorUpdateApproverAssignment.objects.get(
            user=self.approver,
        )
        assignment.development = None
        assignment.project = self.project
        assignment.save()
        self.client.force_authenticate(self.approver)
        denied = self.review(update_data["id"])
        self.assertIn(denied.status_code, (403, 404))

    def test_approver_cannot_self_approve(self):
        manager_role = Role.objects.get(code="investor-update-manager")
        RoleAssignment.objects.create(
            user=self.approver,
            role=manager_role,
            organization=self.organization,
        )
        self.client.force_authenticate(self.approver)
        update_data = self.create_update()
        self.submit(update_data["id"])
        self.assertEqual(self.review(update_data["id"]).status_code, 403)

    def test_group_membership_is_snapshotted_when_published(self):
        group_response = self.client.post(
            "/api/investor-relations/management/audience-groups/",
            {
                "organization": str(self.organization.pk),
                "name": "Road project financiers",
                "relationships": [str(self.relationship.pk)],
            },
            format="json",
        )
        self.assertEqual(group_response.status_code, 201, group_response.data)
        group_id = group_response.data["data"]["id"]
        create_event = AuditLog.objects.filter(
            entity_type="investor_relations.investoraudiencegroup",
            entity_id=group_id,
            action=AuditAction.CREATE,
        ).first()
        self.assertEqual(
            create_event.metadata["relationship_ids"],
            [str(self.relationship.pk)],
        )
        update_data = self.create_update(
            audience_relationships=[],
            audience_groups=[group_id],
        )
        self.publish_update(update_data["id"])
        update = InvestorUpdate.objects.get(pk=update_data["id"])
        self.assertEqual(
            set(update.published_recipients.values_list("pk", flat=True)),
            {self.relationship.pk},
        )

        group = InvestorAudienceGroup.objects.get(pk=group_id)
        membership_update = self.client.patch(
            f"/api/investor-relations/management/audience-groups/{group.pk}/",
            {"relationships": [str(self.relationship.pk), str(self.other_relationship.pk)]},
            format="json",
        )
        self.assertEqual(membership_update.status_code, 200, membership_update.data)
        self.assertEqual(
            set(update.published_recipients.values_list("pk", flat=True)),
            {self.relationship.pk},
        )
        membership_event = AuditLog.objects.filter(
            entity_type="investor_relations.investoraudiencegroup",
            entity_id=str(group.pk),
            action=AuditAction.UPDATE,
        ).first()
        self.assertEqual(
            set(membership_event.metadata["relationship_ids"]),
            {str(self.relationship.pk), str(self.other_relationship.pk)},
        )
        self.client.force_authenticate(self.other_investor)
        updates = self.client.get("/api/investor-relations/updates/")
        self.assertEqual(updates.status_code, 200)
        self.assertEqual(updates.data["data"], [])
        self.assertEqual(
            self.client.get(
                f"/api/investor-relations/updates/{update.pk}/"
            ).status_code,
            404,
        )

    def test_manager_can_assign_approver_to_a_specific_project(self):
        response = self.client.post(
            "/api/investor-relations/management/approver-assignments/",
            {
                "organization": str(self.organization.pk),
                "user": str(self.approver.pk),
                "project": str(self.project.pk),
                "is_active": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.data)
        assignment = InvestorUpdateApproverAssignment.objects.get(
            pk=response.data["data"]["id"],
        )
        self.assertEqual(assignment.project_id, self.project.pk)
        self.assertEqual(assignment.assigned_by, self.manager)

    def test_out_of_scope_or_ungranted_audiences_cannot_be_submitted(self):
        other_project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.project.category,
            name="Private Road",
            code="private-road-updates",
        )
        foreign_relationship = self.make_relationship(
            self.other_investor,
            "Other project relationship",
            project=other_project,
        )
        update_data = self.create_update(
            audience_relationships=[str(foreign_relationship.pk)],
        )
        self.assertEqual(self.submit(update_data["id"]).status_code, 400)

        ungranted = self.make_relationship(
            User.objects.create_user(
                username="ungranted-investor",
                password="Strong-Password-2026!",
            ),
            "No update grant",
        )
        update_data = self.create_update(
            audience_relationships=[str(ungranted.pk)],
        )
        self.assertEqual(self.submit(update_data["id"]).status_code, 400)

    def test_return_and_rejection_require_reasons(self):
        update_data = self.create_update()
        self.assertEqual(self.submit(update_data["id"]).status_code, 200)
        self.client.force_authenticate(self.approver)
        self.assertEqual(
            self.review(update_data["id"], decision="returned").status_code,
            400,
        )
        returned = self.review(
            update_data["id"],
            decision="returned",
            comment="Clarify the reported work section.",
        )
        self.assertEqual(returned.status_code, 200)
        self.assertEqual(
            returned.data["data"]["status"],
            InvestorUpdate.Status.RETURNED,
        )

    def test_correction_creates_new_revision_and_replaces_only_current_content(self):
        original = self.create_update()
        original = self.publish_update(original["id"])
        self.client.force_authenticate(self.manager)
        missing_reason = self.client.post(
            f"/api/investor-relations/management/updates/{original['id']}/revise/",
            {},
            format="json",
        )
        self.assertEqual(missing_reason.status_code, 400)
        revised = self.client.post(
            f"/api/investor-relations/management/updates/{original['id']}/revise/",
            {"reason": "Corrected the referenced work area."},
            format="json",
        )
        self.assertEqual(revised.status_code, 201, revised.data)
        revision = revised.data["data"]
        self.assertEqual(revision["revision_number"], 2)
        self.assertEqual(
            revision["revision_reason"],
            "Corrected the referenced work area.",
        )
        revision_event = AuditLog.objects.get(
            entity_type="investor_relations.investorupdate",
            entity_id=revision["id"],
            action=AuditAction.CREATE,
        )
        self.assertIn("revision_reason", revision_event.metadata["changed_fields"])
        self.client.patch(
            f"/api/investor-relations/management/updates/{revision['id']}/",
            {"title": "Corrected road works update"},
            format="json",
        )
        self.publish_update(revision["id"])
        original_record = InvestorUpdate.objects.get(pk=original["id"])
        self.assertEqual(original_record.status, InvestorUpdate.Status.SUPERSEDED)

        self.client.force_authenticate(self.investor)
        visible = self.client.get("/api/investor-relations/updates/")
        self.assertEqual([item["id"] for item in visible.data["data"]], [revision["id"]])
        notices = self.client.get("/api/investor-relations/notifications/")
        self.assertIn(
            InvestorUpdateNotification.Type.CORRECTED,
            [item["notification_type"] for item in notices.data["data"]],
        )

    def test_withdrawal_removes_content_and_creates_in_app_notice(self):
        update_data = self.create_update()
        self.publish_update(update_data["id"])
        self.client.force_authenticate(self.approver)
        response = self.client.post(
            f"/api/investor-relations/management/updates/{update_data['id']}/withdraw/",
            {"reason": "The information needs a management correction."},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(
            response.data["data"]["status"],
            InvestorUpdate.Status.WITHDRAWN,
        )
        self.client.force_authenticate(self.investor)
        updates = self.client.get("/api/investor-relations/updates/")
        self.assertEqual(updates.data["data"], [])
        notices = self.client.get("/api/investor-relations/notifications/")
        self.assertIn(
            InvestorUpdateNotification.Type.WITHDRAWN,
            [item["notification_type"] for item in notices.data["data"]],
        )
        self.assertTrue(
            AuditLog.objects.filter(
                entity_id=update_data["id"],
                summary="Investor update withdrawn.",
            ).exists()
        )

    def test_pending_rejected_and_withdrawn_updates_are_not_investor_visible(self):
        pending = self.create_update(
            title="Pending road notice",
            body="This content must remain internal while pending.",
        )
        self.assertEqual(self.submit(pending["id"]).status_code, 200)

        self.client.force_authenticate(self.investor)
        pending_feed = self.client.get("/api/investor-relations/updates/")
        self.assertEqual(pending_feed.status_code, 200)
        self.assertEqual(pending_feed.data["data"], [])
        pending_detail = self.client.get(
            f"/api/investor-relations/updates/{pending['id']}/"
        )
        self.assertIn(pending_detail.status_code, (403, 404))

        self.client.force_authenticate(self.approver)
        rejected = self.review(
            pending["id"],
            decision="rejected",
            comment="Release details require correction.",
        )
        self.assertEqual(rejected.status_code, 200)

        self.client.force_authenticate(self.investor)
        rejected_feed = self.client.get("/api/investor-relations/updates/")
        self.assertEqual(rejected_feed.data["data"], [])
        rejected_detail = self.client.get(
            f"/api/investor-relations/updates/{pending['id']}/"
        )
        self.assertIn(rejected_detail.status_code, (403, 404))

        self.client.force_authenticate(self.manager)
        published = self.publish_update(
            self.create_update(
                title="Withdrawn road notice",
                body="This content will be withdrawn.",
            )["id"]
        )
        self.client.force_authenticate(self.approver)
        withdrawn = self.client.post(
            f"/api/investor-relations/management/updates/{published['id']}/withdraw/",
            {"reason": "The wording is no longer approved."},
            format="json",
        )
        self.assertEqual(withdrawn.status_code, 200, withdrawn.data)

        self.client.force_authenticate(self.investor)
        self.assertEqual(
            self.client.get("/api/investor-relations/updates/").data["data"],
            [],
        )
        withdrawn_detail = self.client.get(
            f"/api/investor-relations/updates/{published['id']}/"
        )
        self.assertIn(withdrawn_detail.status_code, (403, 404))

    def test_announcement_withdrawal_and_grant_revocation_hide_feed_and_notices(self):
        self.grant_announcements(self.relationship)
        announcement = self.create_update(
            content_type=InvestorUpdate.ContentType.ANNOUNCEMENT,
            title="Official project announcement",
            body="Authorized relationship-only announcement.",
        )
        published = self.publish_update(announcement["id"])

        self.client.force_authenticate(self.investor)
        visible = self.client.get("/api/investor-relations/announcements/")
        self.assertEqual(
            [item["id"] for item in visible.data["data"]],
            [published["id"]],
        )

        self.client.force_authenticate(self.approver)
        withdrawn = self.client.post(
            f"/api/investor-relations/management/updates/{published['id']}/withdraw/",
            {"reason": "Announcement revoked by management."},
            format="json",
        )
        self.assertEqual(withdrawn.status_code, 200, withdrawn.data)

        self.client.force_authenticate(self.investor)
        self.assertEqual(
            self.client.get("/api/investor-relations/announcements/").data["data"],
            [],
        )
        self.assertIn(
            "announcement has been withdrawn",
            str(
                self.client.get(
                    "/api/investor-relations/notifications/"
                ).data["data"]
            ).lower(),
        )

        grant = self.relationship.grants.get(
            content_category=InvestorRelationshipGrant.ContentCategory.ANNOUNCEMENTS,
        )
        grant.status = InvestorRelationshipGrant.Status.REVOKED
        grant.revoked_by = self.manager
        grant.save(update_fields=("status", "revoked_by", "updated_at"))
        self.assertEqual(
            self.client.get("/api/investor-relations/announcements/").data["data"],
            [],
        )
        self.assertEqual(
            self.client.get("/api/investor-relations/notifications/").data["data"],
            [],
        )

    def test_approved_updates_require_update_grant_not_announcement_grant(self):
        update_grant = self.relationship.grants.get(
            content_category=InvestorRelationshipGrant.ContentCategory.APPROVED_UPDATES,
        )
        update_grant.status = InvestorRelationshipGrant.Status.REVOKED
        update_grant.save(update_fields=("status", "updated_at"))
        self.grant_announcements(self.relationship)
        update = self.create_update(
            title="Cross-category update",
            body="This update must not use an announcement grant.",
        )
        submitted = self.submit(update["id"])
        self.assertEqual(submitted.status_code, 400)
        self.assertIn("approved-updates grant", str(submitted.data).lower())

    def test_revoking_relationship_or_update_grant_removes_published_content(self):
        update_data = self.create_update()
        self.publish_update(update_data["id"])
        grant = self.relationship.grants.get(
            content_category=InvestorRelationshipGrant.ContentCategory.APPROVED_UPDATES,
        )
        grant.status = InvestorRelationshipGrant.Status.REVOKED
        grant.revoked_by = self.manager
        grant.save(update_fields=("status", "revoked_by", "updated_at"))
        self.client.force_authenticate(self.investor)
        self.assertEqual(
            self.client.get("/api/investor-relations/updates/").data["data"],
            [],
        )
        self.assertEqual(
            self.client.get("/api/investor-relations/notifications/").data["data"],
            [],
        )

        grant.status = InvestorRelationshipGrant.Status.ACTIVE
        grant.save(update_fields=("status", "updated_at"))
        self.relationship.status = InvestorRelationship.Status.REVOKED
        self.relationship.save(update_fields=("status", "updated_at"))
        self.assertEqual(
            self.client.get("/api/investor-relations/updates/").status_code,
            403,
        )

    def test_financial_grants_are_not_effective_or_creatable(self):
        response = self.client.post(
            "/api/investor-relations/grants/",
            {
                "relationship": str(self.relationship.pk),
                "content_category": "financial_summaries",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        InvestorRelationshipGrant.objects.create(
            relationship=self.relationship,
            content_category=InvestorRelationshipGrant.ContentCategory.FINANCIAL_SUMMARIES,
        )
        self.assertFalse(
            active_grants_for_user(
                self.investor,
                category=InvestorRelationshipGrant.ContentCategory.FINANCIAL_SUMMARIES,
            ).exists()
        )
        admin_form = InvestorRelationshipGrantInlineForm(
            data={
                "relationship": str(self.relationship.pk),
                "content_category": InvestorRelationshipGrant.ContentCategory.FINANCIAL_SUMMARIES,
                "status": InvestorRelationshipGrant.Status.ACTIVE,
                "effective_from": datetime.date.today().isoformat(),
            },
        )
        self.assertFalse(admin_form.is_valid())
        self.assertIn("financial disclosure is disabled", str(admin_form.errors).lower())

    def create_milestone_evidence(self, work_package, report_date):
        report = SiteReport.objects.create(
            project=self.project,
            report_date=report_date,
            status=SiteReport.Status.APPROVED,
            submitted_by=self.manager,
            reviewed_by=self.approver,
            reviewed_at=timezone.now(),
        )
        return report

    def test_investor_reads_only_approved_milestones_and_complete_reviewed_progress(self):
        work_package = WorkPackage.objects.create(
            project=self.project,
            name="Drainage",
            code="drainage-investor",
            sequence=1,
        )
        first_task = Task.objects.create(
            project=self.project,
            work_package=work_package,
            name="North channel",
            code="north-channel-investor",
            planned_quantity=100,
            planned_unit="m",
        )
        second_task = Task.objects.create(
            project=self.project,
            work_package=work_package,
            name="South channel",
            code="south-channel-investor",
            sequence=2,
            planned_quantity=50,
            planned_unit="m",
        )
        achieved_date = datetime.date(2026, 12, 11)
        milestone = Milestone.objects.create(
            project=self.project,
            work_package=work_package,
            name="Drainage section",
            code="drainage-section-investor",
            target_date=datetime.date(2027, 1, 15),
            achieved_date=achieved_date,
            status=Milestone.Status.ACHIEVED,
        )
        report = self.create_milestone_evidence(work_package, achieved_date)
        SiteReportActivity.objects.create(
            report=report,
            work_package=work_package,
            task=first_task,
            description="Reviewed north channel work",
            quantity=40,
            unit="m",
            sequence=1,
        )
        self.client.force_authenticate(self.manager)
        request = self.client.post(
            "/api/investor-relations/management/milestone-disclosures/",
            {"milestone": str(milestone.pk)},
            format="json",
        )
        self.assertEqual(request.status_code, 201, request.data)
        disclosure_id = request.data["data"]["id"]

        InvestorRelationshipGrant.objects.create(
            relationship=self.relationship,
            content_category=InvestorRelationshipGrant.ContentCategory.MILESTONES,
        )
        self.client.force_authenticate(self.investor)
        before_approval = self.client.get(
            f"/api/investor-relations/projects/{self.project.pk}/"
        )
        self.assertEqual(before_approval.data["data"]["milestones"], [])
        self.assertEqual(before_approval.data["data"]["verified_progress"], [])

        self.client.force_authenticate(self.manager)
        self.assertEqual(
            self.client.post(
                f"/api/investor-relations/management/milestone-disclosures/{disclosure_id}/approve/",
                {},
                format="json",
            ).status_code,
            403,
        )
        self.client.force_authenticate(self.approver)
        approved = self.client.post(
            f"/api/investor-relations/management/milestone-disclosures/{disclosure_id}/approve/",
            {},
            format="json",
        )
        self.assertEqual(approved.status_code, 200, approved.data)
        self.assertTrue(approved.data["data"]["has_approved_evidence"])
        self.assertFalse(approved.data["data"]["can_approve"])
        audit_event = AuditLog.objects.filter(
            entity_type="investor_relations.investormilestonedisclosure",
            entity_id=disclosure_id,
            action=AuditAction.APPROVAL,
        ).first()
        self.assertEqual(audit_event.actor, self.approver)

        self.client.force_authenticate(self.investor)
        disclosed = self.client.get(
            f"/api/investor-relations/projects/{self.project.pk}/"
        )
        self.assertEqual(
            [item["id"] for item in disclosed.data["data"]["milestones"]],
            [str(milestone.pk)],
        )
        self.assertEqual(disclosed.data["data"]["verified_progress"], [])

        SiteReportActivity.objects.create(
            report=report,
            work_package=work_package,
            task=second_task,
            description="Reviewed south channel work",
            quantity=25,
            unit="m",
            sequence=2,
        )
        disclosed = self.client.get(
            f"/api/investor-relations/projects/{self.project.pk}/"
        )
        self.assertEqual(
            disclosed.data["data"]["verified_progress"],
            [{
                "work_package_id": str(work_package.pk),
                "work_package": work_package.name,
                "unit": "m",
                "planned_quantity": "150",
                "reviewed_quantity": "65",
                "reviewed_progress_percent": 43,
            }],
        )
        self.assertNotIn("project_progress_percent", disclosed.data["data"])
        self.assertEqual(disclosed["Cache-Control"], "private, no-store")

        export = self.client.get(
            f"/api/investor-relations/projects/{self.project.pk}/milestones/export/"
        )
        self.assertEqual(export.status_code, 200)
        self.assertEqual(len(export.content.decode().splitlines()), 2)

    def test_milestone_approval_requires_evidence_by_achieved_date_and_withdrawal_hides_it(self):
        work_package = WorkPackage.objects.create(
            project=self.project,
            name="Road base",
            code="road-base-investor",
            sequence=1,
        )
        achieved_date = datetime.date(2026, 12, 10)
        milestone = Milestone.objects.create(
            project=self.project,
            work_package=work_package,
            name="Road base complete",
            code="road-base-complete-investor",
            target_date=datetime.date(2026, 12, 20),
            achieved_date=achieved_date,
            status=Milestone.Status.ACHIEVED,
        )
        report = self.create_milestone_evidence(
            work_package,
            datetime.date(2026, 12, 11),
        )
        self.client.force_authenticate(self.manager)
        requested = self.client.post(
            "/api/investor-relations/management/milestone-disclosures/",
            {"milestone": str(milestone.pk)},
            format="json",
        )
        disclosure_id = requested.data["data"]["id"]
        self.client.force_authenticate(self.approver)
        invalid_evidence = self.client.post(
            f"/api/investor-relations/management/milestone-disclosures/{disclosure_id}/approve/",
            {},
            format="json",
        )
        self.assertEqual(invalid_evidence.status_code, 400)

        report.report_date = achieved_date
        report.save(update_fields=("report_date",))
        SiteReportActivity.objects.create(
            report=report,
            work_package=work_package,
            description="Reviewed road base evidence",
            quantity=30,
            unit="m",
        )
        approved = self.client.post(
            f"/api/investor-relations/management/milestone-disclosures/{disclosure_id}/approve/",
            {},
            format="json",
        )
        self.assertEqual(approved.status_code, 200, approved.data)
        InvestorRelationshipGrant.objects.create(
            relationship=self.relationship,
            content_category=InvestorRelationshipGrant.ContentCategory.MILESTONES,
        )
        self.client.force_authenticate(self.investor)
        published = self.client.get(
            f"/api/investor-relations/projects/{self.project.pk}/"
        )
        self.assertEqual(len(published.data["data"]["milestones"]), 1)

        report.status = SiteReport.Status.RETURNED
        report.save(update_fields=("status",))
        invalidated = self.client.get(
            f"/api/investor-relations/projects/{self.project.pk}/"
        )
        self.assertEqual(invalidated.data["data"]["milestones"], [])
        report.status = SiteReport.Status.APPROVED
        report.save(update_fields=("status",))
        milestone.name = "Road base independently confirmed"
        milestone.save(update_fields=("name",))
        stale = self.client.get(
            f"/api/investor-relations/projects/{self.project.pk}/"
        )
        self.assertEqual(stale.data["data"]["milestones"], [])
        self.client.force_authenticate(self.approver)
        reapproved = self.client.post(
            f"/api/investor-relations/management/milestone-disclosures/{disclosure_id}/approve/",
            {},
            format="json",
        )
        self.assertEqual(reapproved.status_code, 200, reapproved.data)
        self.client.force_authenticate(self.investor)
        refreshed = self.client.get(
            f"/api/investor-relations/projects/{self.project.pk}/"
        )
        self.assertEqual(
            refreshed.data["data"]["milestones"][0]["name"],
            "Road base independently confirmed",
        )

        self.client.force_authenticate(self.approver)
        missing_reason = self.client.post(
            f"/api/investor-relations/management/milestone-disclosures/{disclosure_id}/withdraw/",
            {},
            format="json",
        )
        self.assertEqual(missing_reason.status_code, 400)
        withdrawn = self.client.post(
            f"/api/investor-relations/management/milestone-disclosures/{disclosure_id}/withdraw/",
            {"reason": "The verification record was corrected."},
            format="json",
        )
        self.assertEqual(withdrawn.status_code, 200, withdrawn.data)
        self.client.force_authenticate(self.investor)
        hidden = self.client.get(
            f"/api/investor-relations/projects/{self.project.pk}/"
        )
        self.assertEqual(hidden.data["data"]["milestones"], [])

    def create_document_version_for_disclosure(self, title="Investor-approved drawing"):
        category = DocumentCategory.objects.create(
            organization=self.organization,
            name="Investor Shareable Documents",
            code=f"investor-shareable-{Document.objects.count()}",
        )
        document = Document.objects.create(
            project=self.project,
            category=category,
            title=title,
            description="Reviewed project drawing.",
            created_by=self.manager,
        )
        version = create_document_version(
            document,
            SimpleUploadedFile(
                "road-drawing.pdf",
                b"%PDF-1.7\nsynthetic project drawing",
            ),
            self.manager,
        )
        return document, version

    def request_document_disclosure(self, document_version, relationship=None):
        return self.client.post(
            "/api/investor-relations/management/document-disclosures/",
            {
                "document_version": str(document_version.pk),
                "audience_relationships": [
                    str((relationship or self.relationship).pk),
                ],
            },
            format="json",
        )

    def grant_document_access(self, relationship):
        return InvestorRelationshipGrant.objects.create(
            relationship=relationship,
            content_category=InvestorRelationshipGrant.ContentCategory.DOCUMENTS,
        )

    def test_investor_document_requires_scoped_approval_and_exact_recipient(self):
        document, version = self.create_document_version_for_disclosure()
        self.grant_document_access(self.relationship)
        self.grant_document_access(self.other_relationship)

        self.client.force_authenticate(self.investor)
        before_publication = self.client.get("/api/documents/")
        self.assertEqual(before_publication.status_code, 200)
        self.assertEqual(before_publication.data["data"]["results"], [])
        self.assertIn(
            self.client.get(f"/api/documents/{document.pk}/").status_code,
            (403, 404),
        )

        self.client.force_authenticate(self.manager)
        requested = self.request_document_disclosure(version)
        self.assertEqual(requested.status_code, 201, requested.data)
        disclosure_id = requested.data["data"]["id"]
        self.assertEqual(requested.data["data"]["status"], InvestorDocumentDisclosure.Status.DRAFT)

        self.client.force_authenticate(self.other_investor)
        not_selected = self.client.get("/api/documents/")
        self.assertEqual(not_selected.status_code, 200)
        self.assertEqual(not_selected.data["data"]["results"], [])
        self.assertIn(
            self.client.get(
                f"/api/documents/{document.pk}/versions/{version.pk}/download/"
            ).status_code,
            (403, 404),
        )

        self.client.force_authenticate(self.approver)
        approved = self.client.post(
            f"/api/investor-relations/management/document-disclosures/{disclosure_id}/approve/",
            {},
            format="json",
        )
        self.assertEqual(approved.status_code, 200, approved.data)

        self.client.force_authenticate(self.investor)
        document_notifications = self.client.get(
            "/api/investor-relations/notifications/"
        )
        self.assertIn(
            "document_published",
            [
                item["notification_type"]
                for item in document_notifications.data["data"]
            ],
        )
        visible = self.client.get("/api/documents/")
        self.assertEqual(visible["Cache-Control"], "private, no-store")
        self.assertEqual(
            [row["id"] for row in visible.data["data"]["results"]],
            [str(document.pk)],
        )
        versions = self.client.get(f"/api/documents/{document.pk}/versions/")
        self.assertEqual(versions["Cache-Control"], "private, no-store")
        self.assertEqual(
            [row["id"] for row in versions.data["data"]],
            [str(version.pk)],
        )
        download = self.client.get(
            f"/api/documents/{document.pk}/versions/{version.pk}/download/"
        )
        self.assertEqual(download.status_code, 200)
        self.assertEqual(download["Cache-Control"], "private, no-store")
        self.assertEqual(
            b"".join(download.streaming_content),
            b"%PDF-1.7\nsynthetic project drawing",
        )

        grant = self.relationship.grants.get(
            content_category=InvestorRelationshipGrant.ContentCategory.DOCUMENTS,
        )
        grant.status = InvestorRelationshipGrant.Status.REVOKED
        grant.revoked_by = self.manager
        grant.revoked_at = timezone.now()
        grant.save(update_fields=("status", "revoked_by", "revoked_at", "updated_at"))
        revoked = self.client.get("/api/documents/")
        self.assertEqual(revoked.status_code, 403)
        self.assertIn(
            self.client.get(
                f"/api/documents/{document.pk}/versions/{version.pk}/download/"
            ).status_code,
            (403, 404),
        )

    def test_new_document_version_invalidates_publication_and_withdrawal_revokes_file_access(self):
        document, version_one = self.create_document_version_for_disclosure(
            "Versioned investor drawing",
        )
        self.grant_document_access(self.relationship)
        self.client.force_authenticate(self.manager)
        first_request = self.request_document_disclosure(version_one)
        self.assertEqual(first_request.status_code, 201, first_request.data)
        first_disclosure_id = first_request.data["data"]["id"]

        self.client.force_authenticate(self.approver)
        first_approval = self.client.post(
            f"/api/investor-relations/management/document-disclosures/{first_disclosure_id}/approve/",
            {},
            format="json",
        )
        self.assertEqual(first_approval.status_code, 200, first_approval.data)

        version_two = create_document_version(
            document,
            SimpleUploadedFile(
                "road-drawing-revised.pdf",
                b"%PDF-1.7\nrevised synthetic project drawing",
            ),
            self.manager,
        )
        self.client.force_authenticate(self.investor)
        stale = self.client.get("/api/documents/")
        self.assertEqual(stale.data["data"]["results"], [])
        self.assertIn(
            self.client.get(
                f"/api/documents/{document.pk}/versions/{version_one.pk}/download/"
            ).status_code,
            (403, 404),
        )

        self.client.force_authenticate(self.manager)
        second_request = self.request_document_disclosure(version_two)
        self.assertEqual(second_request.status_code, 201, second_request.data)
        second_disclosure_id = second_request.data["data"]["id"]
        self.client.force_authenticate(self.approver)
        second_approval = self.client.post(
            f"/api/investor-relations/management/document-disclosures/{second_disclosure_id}/approve/",
            {},
            format="json",
        )
        self.assertEqual(second_approval.status_code, 200, second_approval.data)

        self.client.force_authenticate(self.investor)
        current = self.client.get("/api/documents/")
        self.assertEqual(len(current.data["data"]["results"]), 1)
        current_versions = self.client.get(
            f"/api/documents/{document.pk}/versions/"
        )
        self.assertEqual(
            [row["id"] for row in current_versions.data["data"]],
            [str(version_two.pk)],
        )

        self.client.force_authenticate(self.approver)
        withdrawn = self.client.post(
            f"/api/investor-relations/management/document-disclosures/{second_disclosure_id}/withdraw/",
            {"reason": "The revised drawing needs correction."},
            format="json",
        )
        self.assertEqual(withdrawn.status_code, 200, withdrawn.data)
        self.client.force_authenticate(self.investor)
        after_withdrawal = self.client.get("/api/documents/")
        self.assertEqual(after_withdrawal.data["data"]["results"], [])
        notifications = self.client.get("/api/investor-relations/notifications/")
        self.assertEqual(
            notifications.data["data"][0]["notification_type"],
            "document_withdrawn",
        )

    def test_document_disclosure_rejects_ungranted_and_out_of_scope_relationships(self):
        _, version = self.create_document_version_for_disclosure(
            "Restricted project drawing",
        )
        self.client.force_authenticate(self.manager)
        missing_grant = self.request_document_disclosure(version)
        self.assertEqual(missing_grant.status_code, 400)
        self.assertIn("audience", missing_grant.data["errors"])
        self.assertFalse(InvestorDocumentDisclosure.objects.exists())

        other_project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=ProjectCategory.objects.get(code="infrastructure-updates"),
            name="Other Investor Project",
            code="other-investor-project",
        )
        out_of_scope_relationship = self.make_relationship(
            self.other_investor,
            "Other project relationship",
            project=other_project,
        )
        self.grant_document_access(out_of_scope_relationship)
        outside_scope = self.request_document_disclosure(
            version,
            out_of_scope_relationship,
        )
        self.assertEqual(outside_scope.status_code, 400)
        self.assertIn("audience", outside_scope.data["errors"])
        self.assertFalse(InvestorDocumentDisclosure.objects.exists())
