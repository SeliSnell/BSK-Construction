import uuid
from types import SimpleNamespace

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import RequestFactory, TestCase

from apps.accounts.models import AccessPermission, Role, RoleAssignment
from apps.audit.admin_mixins import AuditTrackedModelAdmin
from apps.audit.models import AuditAction, AuditLog
from apps.audit.permissions import filter_audit_logs_for_user, user_can_view_audit
from apps.audit.services import record_audit_event
from apps.organizations.models import Organization


class AuditLogTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="audit-user",
            password="Strong-Password-2026!",
        )
        self.organization = Organization.objects.create(
            name="Development Org",
            code="development-org",
        )

    def test_record_audit_event_captures_actor_scope_and_metadata(self):
        event = record_audit_event(
            actor=self.user,
            action=AuditAction.CREATE,
            entity=self.organization,
            summary="Created organization.",
            metadata={"changed_fields": ["name", "code"]},
        )

        self.assertEqual(event.actor, self.user)
        self.assertEqual(event.actor_identifier, self.user.get_username())
        self.assertEqual(event.organization_id, self.organization.pk)
        self.assertEqual(event.entity_type, "organizations.organization")
        self.assertEqual(event.entity_id, str(self.organization.pk))
        self.assertEqual(event.metadata, {"changed_fields": ["name", "code"]})

    def test_audit_records_are_append_only(self):
        event = record_audit_event(
            actor=self.user,
            action=AuditAction.CREATE,
            entity=self.organization,
            summary="Created organization.",
        )

        event.summary = "Changed summary."
        with self.assertRaises(ValidationError):
            event.save()
        with self.assertRaises(ValidationError):
            event.delete()
        with self.assertRaises(ValidationError):
            AuditLog.objects.filter(pk=event.pk).update(summary="Changed summary.")
        with self.assertRaises(ValidationError):
            AuditLog.objects.filter(pk=event.pk).delete()

    def test_role_permission_changes_get_a_distinct_audit_action(self):
        role = Role.objects.create(
            code="audit-test-role",
            name="Audit Test Role",
        )
        role.permissions.add(AccessPermission.objects.get(code="audit-view"))
        request = RequestFactory().post("/admin/")
        request.user = self.user
        model_admin = AuditTrackedModelAdmin(Role, admin.site)
        model_admin.save_model(
            request,
            role,
            SimpleNamespace(changed_data=["permissions"]),
            change=True,
        )
        event = AuditLog.objects.get(
            entity_type="accounts.role",
            entity_id=str(role.pk),
        )

        self.assertEqual(event.action, AuditAction.PERMISSION_CHANGE)
        self.assertEqual(event.metadata, {"changed_fields": ["permissions"]})


class AuditAdminTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="admin-auditor",
            password="Strong-Password-2026!",
        )
        self.request = RequestFactory().post("/admin/")
        self.request.user = self.user

    def test_admin_model_changes_are_audited_without_field_values(self):
        model_admin = AuditTrackedModelAdmin(Organization, admin.site)
        organization = Organization(name="Development Org", code="development-org")

        model_admin.save_model(
            self.request,
            organization,
            SimpleNamespace(changed_data=["name", "code"]),
            change=False,
        )
        organization.name = "Updated Development Org"
        model_admin.save_model(
            self.request,
            organization,
            SimpleNamespace(changed_data=["name"]),
            change=True,
        )

        events = AuditLog.objects.filter(
            entity_type="organizations.organization",
            entity_id=str(organization.pk),
        )
        self.assertEqual(events.count(), 2)
        update_event = events.get(action=AuditAction.UPDATE)
        self.assertEqual(update_event.actor, self.user)
        self.assertEqual(update_event.organization_id, organization.pk)
        self.assertEqual(update_event.metadata, {"changed_fields": ["name"]})
        self.assertNotIn("Development Org", str(update_event.metadata))


class AuditPermissionTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username="scoped-auditor",
            password="Strong-Password-2026!",
        )
        self.organization = Organization.objects.create(
            name="Development Org",
            code="development-org",
        )
        self.other_organization = Organization.objects.create(
            name="Other Org",
            code="other-org",
        )
        audit_permission = AccessPermission.objects.get(code="audit-view")
        self.role = Role.objects.create(
            code="scoped-auditor-role",
            name="Scoped Auditor",
        )
        self.role.permissions.add(audit_permission)

    def create_event(self, organization_id=None, project_id=None):
        return AuditLog.objects.create(
            action=AuditAction.UPDATE,
            entity_type="projects.project",
            entity_id=str(uuid.uuid4()),
            organization_id=organization_id,
            project_id=project_id,
            summary="Updated project.",
        )

    def test_project_audit_grant_only_exposes_matching_project_and_organization(self):
        project_id = uuid.uuid4()
        RoleAssignment.objects.create(
            user=self.user,
            role=self.role,
            organization=self.organization,
            project_id=project_id,
        )
        matching = self.create_event(self.organization.pk, project_id)
        wrong_project = self.create_event(self.organization.pk, uuid.uuid4())
        wrong_organization = self.create_event(self.other_organization.pk, project_id)
        organization_event = self.create_event(self.organization.pk)

        visible_ids = set(
            filter_audit_logs_for_user(AuditLog.objects.all(), self.user).values_list(
                "id",
                flat=True,
            )
        )

        self.assertEqual(visible_ids, {matching.pk})
        self.assertTrue(user_can_view_audit(self.user))
        self.assertNotIn(wrong_project.pk, visible_ids)
        self.assertNotIn(wrong_organization.pk, visible_ids)
        self.assertNotIn(organization_event.pk, visible_ids)

    def test_organization_audit_grant_exposes_organization_events(self):
        RoleAssignment.objects.create(
            user=self.user,
            role=self.role,
            organization=self.organization,
        )
        organization_event = self.create_event(self.organization.pk)
        project_event = self.create_event(self.organization.pk, uuid.uuid4())
        other_event = self.create_event(self.other_organization.pk)

        visible_ids = set(
            filter_audit_logs_for_user(AuditLog.objects.all(), self.user).values_list(
                "id",
                flat=True,
            )
        )

        self.assertEqual(visible_ids, {organization_event.pk, project_event.pk})
        self.assertNotIn(other_event.pk, visible_ids)
