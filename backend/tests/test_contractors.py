from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import AccessPermission, Role, RoleAssignment
from apps.audit.models import AuditAction, AuditLog
from apps.organizations.models import Organization
from apps.projects.models import (
    Contractor,
    Development,
    DevelopmentPhase,
    Project,
    ProjectCategory,
    ProjectContractor,
)
from apps.contractors.models import Contract, ContractorProgressSubmission


class ContractorContractsAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        User = get_user_model()

        self.manager = User.objects.create_user(
            username="contracts-manager",
            password="Strong-Password-2026!",
        )
        self.viewer = User.objects.create_user(
            username="contracts-viewer",
            password="Strong-Password-2026!",
        )
        self.unauthorized = User.objects.create_user(
            username="contracts-noaccess",
            password="Strong-Password-2026!",
        )

        self.organization = Organization.objects.create(
            name="BSK Contracts Org",
            code="bsk-contracts-org",
        )
        self.other_org = Organization.objects.create(
            name="Other Contracts Org",
            code="other-contracts-org",
        )

        # Roles
        manage_role = Role.objects.create(
            code="contracts-manage-role",
            name="Contracts Manage Role",
        )
        manage_role.permissions.add(
            AccessPermission.objects.get(code="contracts-view"),
            AccessPermission.objects.get(code="contractors-manage"),
            AccessPermission.objects.get(code="contractors-view"),
        )
        RoleAssignment.objects.create(
            user=self.manager,
            role=manage_role,
            organization=self.organization,
        )

        view_role = Role.objects.create(
            code="contracts-view-role",
            name="Contracts View Role",
        )
        view_role.permissions.add(
            AccessPermission.objects.get(code="contracts-view"),
            AccessPermission.objects.get(code="contractors-view"),
        )
        RoleAssignment.objects.create(
            user=self.viewer,
            role=view_role,
            organization=self.organization,
        )

        # Project hierarchy
        self.development = Development.objects.create(
            organization=self.organization,
            name="BSK Phase One",
            code="bsk-phase-one",
        )
        self.phase = DevelopmentPhase.objects.create(
            development=self.development,
            name="Phase One",
            code="phase-one",
            sequence=1,
        )
        self.category = ProjectCategory.objects.create(
            organization=self.organization,
            name="Infrastructure",
            code="infrastructure",
        )
        self.project = Project.objects.create(
            organization=self.organization,
            development_phase=self.phase,
            category=self.category,
            name="Road Construction A",
            code="road-a",
        )

        # Contractor and assignment
        self.contractor = Contractor.objects.create(
            organization=self.organization,
            name="Build Fast Ltd",
            code="build-fast",
        )
        self.assignment = ProjectContractor.objects.create(
            project=self.project,
            contractor=self.contractor,
            role_title="Main Contractor",
        )

        # A contract
        self.contract = Contract.objects.create(
            assignment=self.assignment,
            contract_number="BSK-001",
            contract_type=Contract.ContractType.LUMP_SUM,
            value="500000.00",
            status=Contract.Status.ACTIVE,
        )

    def _auth(self, user):
        self.client.force_authenticate(user=user)

    # ------------------------------------------------------------------ #
    # List
    # ------------------------------------------------------------------ #

    def test_manager_can_list_contracts(self):
        self._auth(self.manager)
        response = self.client.get("/api/contractors/contracts/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [c["id"] for c in response.data["data"]["results"]]
        self.assertIn(str(self.contract.pk), ids)

    def test_contractor_manager_can_view_contracts_without_separate_read_grant(self):
        user = get_user_model().objects.create_user(
            username="contract-manage-only",
            password="Strong-Password-2026!",
        )
        role = Role.objects.create(code="contract-manage-only-role", name="Contract Manager Only")
        role.permissions.add(AccessPermission.objects.get(code="contractors-manage"))
        RoleAssignment.objects.create(user=user, role=role, organization=self.organization)
        self._auth(user)
        response = self.client.get("/api/contractors/contracts/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [contract["id"] for contract in response.data["data"]["results"]]
        self.assertIn(str(self.contract.pk), ids)

    def test_finance_viewer_can_read_project_contracts(self):
        user = get_user_model().objects.create_user(
            username="contracts-finance-view",
            password="Strong-Password-2026!",
        )
        role = Role.objects.create(code="contracts-finance-view-role", name="Finance Contract Viewer")
        role.permissions.add(AccessPermission.objects.get(code="finance-view"))
        RoleAssignment.objects.create(user=user, role=role, organization=self.organization)
        self._auth(user)
        response = self.client.get("/api/contractors/contracts/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [contract["id"] for contract in response.data["data"]["results"]]
        self.assertIn(str(self.contract.pk), ids)

    def test_viewer_can_list_contracts(self):
        self._auth(self.viewer)
        response = self.client.get("/api/contractors/contracts/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_unauthorized_cannot_list_contracts(self):
        self._auth(self.unauthorized)
        response = self.client.get("/api/contractors/contracts/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_unauthenticated_cannot_list_contracts(self):
        response = self.client.get("/api/contractors/contracts/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    # ------------------------------------------------------------------ #
    # Queryset scoping
    # ------------------------------------------------------------------ #

    def test_list_scoped_to_manager_organization(self):
        # Contract in another org's project must not appear
        other_dev = Development.objects.create(
            organization=self.other_org,
            name="Other Dev",
            code="other-dev",
        )
        other_phase = DevelopmentPhase.objects.create(
            development=other_dev,
            name="Other Phase",
            code="other-phase",
            sequence=1,
        )
        other_category = ProjectCategory.objects.create(
            organization=self.other_org,
            name="Other Cat",
            code="other-cat",
        )
        other_project = Project.objects.create(
            organization=self.other_org,
            development_phase=other_phase,
            category=other_category,
            name="Other Project",
            code="other-project",
        )
        other_contractor = Contractor.objects.create(
            organization=self.other_org,
            name="Other Builder",
            code="other-builder",
        )
        other_assignment = ProjectContractor.objects.create(
            project=other_project,
            contractor=other_contractor,
        )
        Contract.objects.create(
            assignment=other_assignment,
            contract_number="OTHER-001",
            value="100000.00",
        )
        self._auth(self.manager)
        response = self.client.get("/api/contractors/contracts/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [c["id"] for c in response.data["data"]["results"]]
        self.assertEqual(len(ids), 1)
        self.assertEqual(ids[0], str(self.contract.pk))

    # ------------------------------------------------------------------ #
    # Retrieve
    # ------------------------------------------------------------------ #

    def test_manager_can_retrieve_contract(self):
        self._auth(self.manager)
        response = self.client.get(f"/api/contractors/contracts/{self.contract.pk}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["contract_number"], "BSK-001")

    def test_viewer_can_retrieve_contract(self):
        self._auth(self.viewer)
        response = self.client.get(f"/api/contractors/contracts/{self.contract.pk}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_unauthorized_cannot_retrieve_contract(self):
        self._auth(self.unauthorized)
        response = self.client.get(f"/api/contractors/contracts/{self.contract.pk}/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # ------------------------------------------------------------------ #
    # Create
    # ------------------------------------------------------------------ #

    def test_manager_can_create_contract(self):
        self._auth(self.manager)
        payload = {
            "assignment": str(self.assignment.pk),
            "contract_number": "BSK-002",
            "contract_type": "unit_price",
            "value": "250000.00",
            "status": "draft",
        }
        response = self.client.post(
            "/api/contractors/contracts/", payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["data"]["contract_number"], "BSK-002")

    def test_create_audits_the_event(self):
        self._auth(self.manager)
        payload = {
            "assignment": str(self.assignment.pk),
            "contract_number": "BSK-AUDIT",
            "value": "10000.00",
        }
        response = self.client.post(
            "/api/contractors/contracts/", payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        contract_id = response.data["data"]["id"]
        self.assertTrue(
            AuditLog.objects.filter(
                entity_type="contractors.contract",
                entity_id=contract_id,
                action=AuditAction.CREATE,
            ).exists()
        )

    def test_viewer_cannot_create_contract(self):
        self._auth(self.viewer)
        payload = {
            "assignment": str(self.assignment.pk),
            "contract_number": "BSK-X",
            "value": "1000.00",
        }
        response = self.client.post(
            "/api/contractors/contracts/", payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_duplicate_contract_number_per_assignment_rejected(self):
        self._auth(self.manager)
        payload = {
            "assignment": str(self.assignment.pk),
            "contract_number": "BSK-001",  # duplicate
            "value": "5000.00",
        }
        response = self.client.post(
            "/api/contractors/contracts/", payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_contract_end_before_start_rejected(self):
        self._auth(self.manager)
        payload = {
            "assignment": str(self.assignment.pk),
            "contract_number": "BSK-003",
            "value": "5000.00",
            "start_date": "2026-06-01",
            "end_date": "2026-01-01",
        }
        response = self.client.post(
            "/api/contractors/contracts/", payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_negative_contract_value_rejected(self):
        self._auth(self.manager)
        payload = {
            "assignment": str(self.assignment.pk),
            "contract_number": "BSK-NEG",
            "value": "-1000.00",
        }
        response = self.client.post(
            "/api/contractors/contracts/", payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    # ------------------------------------------------------------------ #
    # Update
    # ------------------------------------------------------------------ #

    def test_manager_can_update_contract(self):
        self._auth(self.manager)
        response = self.client.patch(
            f"/api/contractors/contracts/{self.contract.pk}/",
            {"status": "completed"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.contract.refresh_from_db()
        self.assertEqual(self.contract.status, Contract.Status.COMPLETED)

    def test_update_audits_the_event(self):
        self._auth(self.manager)
        self.client.patch(
            f"/api/contractors/contracts/{self.contract.pk}/",
            {"notes": "Variation approved."},
            format="json",
        )
        self.assertTrue(
            AuditLog.objects.filter(
                entity_type="contractors.contract",
                entity_id=str(self.contract.pk),
                action=AuditAction.UPDATE,
            ).exists()
        )

    def test_viewer_cannot_update_contract(self):
        self._auth(self.viewer)
        response = self.client.patch(
            f"/api/contractors/contracts/{self.contract.pk}/",
            {"status": "closed"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # ------------------------------------------------------------------ #
    # Delete
    # ------------------------------------------------------------------ #

    def test_manager_can_delete_contract(self):
        contract = Contract.objects.create(
            assignment=self.assignment,
            contract_number="BSK-DEL",
            value="1000.00",
        )
        self._auth(self.manager)
        response = self.client.delete(f"/api/contractors/contracts/{contract.pk}/")
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Contract.objects.filter(pk=contract.pk).exists())

    def test_delete_audits_the_event(self):
        contract = Contract.objects.create(
            assignment=self.assignment,
            contract_number="BSK-DEL-AUDIT",
            value="1000.00",
        )
        contract_id = str(contract.pk)
        self._auth(self.manager)
        self.client.delete(f"/api/contractors/contracts/{contract.pk}/")
        self.assertTrue(
            AuditLog.objects.filter(
                entity_type="contractors.contract",
                entity_id=contract_id,
                action=AuditAction.DELETE,
            ).exists()
        )

    def test_viewer_cannot_delete_contract(self):
        self._auth(self.viewer)
        response = self.client.delete(
            f"/api/contractors/contracts/{self.contract.pk}/"
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # ------------------------------------------------------------------ #
    # Filtering
    # ------------------------------------------------------------------ #

    def test_filter_by_project(self):
        self._auth(self.manager)
        response = self.client.get(
            "/api/contractors/contracts/",
            {"project": str(self.project.pk)},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [c["id"] for c in response.data["data"]["results"]]
        self.assertIn(str(self.contract.pk), ids)

    def test_filter_by_status(self):
        self._auth(self.manager)
        response = self.client.get(
            "/api/contractors/contracts/",
            {"status": "active"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        statuses = [c["status"] for c in response.data["data"]["results"]]
        self.assertTrue(all(s == "active" for s in statuses))


class ContractorProgressSubmissionAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        User = get_user_model()

        self.manager = User.objects.create_user(
            username="submission-manager",
            password="Strong-Password-2026!",
        )
        self.reviewer = User.objects.create_user(
            username="submission-reviewer",
            password="Strong-Password-2026!",
        )
        self.submitter = User.objects.create_user(
            username="submission-contractor",
            password="Strong-Password-2026!",
        )
        self.unauthorized = User.objects.create_user(
            username="submission-noaccess",
            password="Strong-Password-2026!",
        )

        self.organization = Organization.objects.create(
            name="BSK Submissions Org",
            code="bsk-submissions-org",
        )

        manage_role = Role.objects.create(
            code="submissions-manage-role",
            name="Submissions Manage Role",
        )
        manage_role.permissions.add(
            AccessPermission.objects.get(code="contracts-view"),
            AccessPermission.objects.get(code="contractors-manage"),
            AccessPermission.objects.get(code="contractors-view"),
        )
        RoleAssignment.objects.create(
            user=self.manager,
            role=manage_role,
            organization=self.organization,
        )
        RoleAssignment.objects.create(
            user=self.reviewer,
            role=manage_role,
            organization=self.organization,
        )

        # Project → assignment → contract hierarchy
        development = Development.objects.create(
            organization=self.organization,
            name="Submissions Dev",
            code="submissions-dev",
        )
        phase = DevelopmentPhase.objects.create(
            development=development,
            name="Sub Phase",
            code="sub-phase",
            sequence=1,
        )
        category = ProjectCategory.objects.create(
            organization=self.organization,
            name="Roads",
            code="roads",
        )
        self.project = Project.objects.create(
            organization=self.organization,
            development_phase=phase,
            category=category,
            name="Submissions Project",
            code="submissions-project",
        )
        submit_role = Role.objects.create(
            code="progress-submitter-role",
            name="Progress Submitter Role",
        )
        submit_role.permissions.add(
            AccessPermission.objects.get(code="contracts-view"),
            AccessPermission.objects.get(code="contractor-progress-submit"),
        )
        RoleAssignment.objects.create(
            user=self.submitter,
            role=submit_role,
            organization=self.organization,
            project_id=self.project.pk,
        )
        self.contractor = Contractor.objects.create(
            organization=self.organization,
            name="Sub Builder",
            code="sub-builder",
        )
        self.assignment = ProjectContractor.objects.create(
            project=self.project,
            contractor=self.contractor,
        )
        self.contract = Contract.objects.create(
            assignment=self.assignment,
            contract_number="SUB-001",
            value="300000.00",
            status=Contract.Status.ACTIVE,
        )
        self.submission = ContractorProgressSubmission.objects.create(
            contract=self.contract,
            period_start="2026-01-01",
            period_end="2026-01-31",
            completion_percent="25.00",
            description="Foundation works completed.",
        )

    def _auth(self, user):
        self.client.force_authenticate(user=user)

    # ------------------------------------------------------------------ #
    # List / retrieve
    # ------------------------------------------------------------------ #

    def test_manager_can_list_submissions(self):
        self._auth(self.manager)
        response = self.client.get("/api/contractors/progress-submissions/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [s["id"] for s in response.data["data"]["results"]]
        self.assertIn(str(self.submission.pk), ids)

    def test_unauthorized_cannot_list_submissions(self):
        self._auth(self.unauthorized)
        response = self.client.get("/api/contractors/progress-submissions/")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_manager_can_retrieve_submission(self):
        self._auth(self.manager)
        response = self.client.get(
            f"/api/contractors/progress-submissions/{self.submission.pk}/"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["data"]["completion_percent"], "25.00"
        )

    # ------------------------------------------------------------------ #
    # Create
    # ------------------------------------------------------------------ #

    def test_manager_can_create_submission(self):
        self._auth(self.manager)
        payload = {
            "contract": str(self.contract.pk),
            "period_start": "2026-02-01",
            "period_end": "2026-02-28",
            "completion_percent": "50.00",
            "description": "Superstructure works in progress.",
        }
        response = self.client.post(
            "/api/contractors/progress-submissions/", payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["data"]["status"], "draft")

    def test_project_contractor_can_create_own_submission(self):
        self._auth(self.submitter)
        response = self.client.post(
            "/api/contractors/progress-submissions/",
            {
                "contract": str(self.contract.pk),
                "period_start": "2026-02-01",
                "period_end": "2026-02-28",
                "completion_percent": "50.00",
                "description": "Completed drainage trench sections.",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["data"]["created_by"], self.submitter.pk)
        self.assertEqual(response.data["data"]["status"], "draft")

    def test_project_contractor_can_submit_own_claim_but_not_review(self):
        submission = ContractorProgressSubmission.objects.create(
            contract=self.contract,
            period_start="2026-02-01",
            period_end="2026-02-28",
            completion_percent="50.00",
            created_by=self.submitter,
        )
        self._auth(self.submitter)
        response = self.client.post(
            f"/api/contractors/progress-submissions/{submission.pk}/submit/"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["data"]["submitted_by"], self.submitter.pk)

        response = self.client.post(
            f"/api/contractors/progress-submissions/{submission.pk}/review/",
            {"decision": "approved"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_project_contractor_cannot_submit_another_users_claim(self):
        self.submission.status = ContractorProgressSubmission.Status.DRAFT
        self.submission.created_by = self.manager
        self.submission.save()
        self._auth(self.submitter)
        response = self.client.post(
            f"/api/contractors/progress-submissions/{self.submission.pk}/submit/"
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_project_contractor_can_correct_own_returned_claim(self):
        self.submission.status = ContractorProgressSubmission.Status.RETURNED
        self.submission.created_by = self.submitter
        self.submission.save()
        self._auth(self.submitter)
        response = self.client.patch(
            f"/api/contractors/progress-submissions/{self.submission.pk}/",
            {"description": "Updated quantities and work details."},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["data"]["description"],
            "Updated quantities and work details.",
        )

    def test_project_contractor_cannot_create_claim_for_unassigned_project(self):
        other_project = Project.objects.create(
            organization=self.organization,
            development_phase=self.project.development_phase,
            category=self.project.category,
            name="Other Submissions Project",
            code="other-submissions-project",
        )
        other_assignment = ProjectContractor.objects.create(
            project=other_project,
            contractor=self.contractor,
        )
        other_contract = Contract.objects.create(
            assignment=other_assignment,
            contract_number="SUB-OTHER",
            value="100000.00",
            status=Contract.Status.ACTIVE,
        )
        self._auth(self.submitter)
        response = self.client.post(
            "/api/contractors/progress-submissions/",
            {
                "contract": str(other_contract.pk),
                "period_start": "2026-02-01",
                "period_end": "2026-02-28",
                "completion_percent": "20.00",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_create_audits_the_event(self):
        self._auth(self.manager)
        payload = {
            "contract": str(self.contract.pk),
            "period_start": "2026-03-01",
            "period_end": "2026-03-31",
            "completion_percent": "60.00",
        }
        response = self.client.post(
            "/api/contractors/progress-submissions/", payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        sub_id = response.data["data"]["id"]
        self.assertTrue(
            AuditLog.objects.filter(
                entity_type="contractors.contractorprogresssubmission",
                entity_id=sub_id,
                action=AuditAction.CREATE,
            ).exists()
        )

    def test_period_end_before_start_rejected(self):
        self._auth(self.manager)
        payload = {
            "contract": str(self.contract.pk),
            "period_start": "2026-05-31",
            "period_end": "2026-05-01",
            "completion_percent": "10.00",
        }
        response = self.client.post(
            "/api/contractors/progress-submissions/", payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_completion_above_100_rejected(self):
        self._auth(self.manager)
        payload = {
            "contract": str(self.contract.pk),
            "period_start": "2026-04-01",
            "period_end": "2026-04-30",
            "completion_percent": "110.00",
        }
        response = self.client.post(
            "/api/contractors/progress-submissions/", payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_duplicate_period_per_contract_rejected(self):
        self._auth(self.manager)
        payload = {
            "contract": str(self.contract.pk),
            "period_start": "2026-01-01",
            "period_end": "2026-01-31",
            "completion_percent": "30.00",
        }
        response = self.client.post(
            "/api/contractors/progress-submissions/", payload, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    # ------------------------------------------------------------------ #
    # Submit → Review lifecycle
    # ------------------------------------------------------------------ #

    def test_submit_transitions_status(self):
        self._auth(self.manager)
        response = self.client.post(
            f"/api/contractors/progress-submissions/{self.submission.pk}/submit/"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.submission.refresh_from_db()
        self.assertEqual(
            self.submission.status,
            ContractorProgressSubmission.Status.SUBMITTED,
        )
        self.assertIsNotNone(self.submission.submitted_at)
        self.assertEqual(self.submission.submitted_by, self.manager)

    def test_submit_audits_status_change(self):
        self._auth(self.manager)
        self.client.post(
            f"/api/contractors/progress-submissions/{self.submission.pk}/submit/"
        )
        self.assertTrue(
            AuditLog.objects.filter(
                entity_type="contractors.contractorprogresssubmission",
                entity_id=str(self.submission.pk),
                action=AuditAction.STATUS_CHANGE,
            ).exists()
        )

    def test_cannot_submit_already_submitted(self):
        self.submission.status = ContractorProgressSubmission.Status.SUBMITTED
        self.submission.save()
        self._auth(self.manager)
        response = self.client.post(
            f"/api/contractors/progress-submissions/{self.submission.pk}/submit/"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_review_approve_transitions_status(self):
        self.submission.status = ContractorProgressSubmission.Status.SUBMITTED
        self.submission.submitted_by = self.manager
        self.submission.save()
        self._auth(self.reviewer)
        response = self.client.post(
            f"/api/contractors/progress-submissions/{self.submission.pk}/review/",
            {"decision": "approved", "reviewer_comment": "Looks good."},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.submission.refresh_from_db()
        self.assertEqual(
            self.submission.status,
            ContractorProgressSubmission.Status.APPROVED,
        )
        self.assertEqual(self.submission.reviewer_comment, "Looks good.")
        self.assertEqual(self.submission.reviewed_by, self.reviewer)

    def test_review_return_transitions_status(self):
        self.submission.status = ContractorProgressSubmission.Status.SUBMITTED
        self.submission.save()
        self._auth(self.reviewer)
        response = self.client.post(
            f"/api/contractors/progress-submissions/{self.submission.pk}/review/",
            {
                "decision": "returned",
                "reviewer_comment": "Please include the measured work quantities.",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.submission.refresh_from_db()
        self.assertEqual(
            self.submission.status,
            ContractorProgressSubmission.Status.RETURNED,
        )
        self.assertEqual(
            self.submission.reviewer_comment,
            "Please include the measured work quantities.",
        )

    def test_return_requires_a_reviewer_comment(self):
        self.submission.status = ContractorProgressSubmission.Status.SUBMITTED
        self.submission.save()
        self._auth(self.reviewer)
        response = self.client.post(
            f"/api/contractors/progress-submissions/{self.submission.pk}/review/",
            {"decision": "returned", "reviewer_comment": "   "},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_review_rejects_invalid_decision(self):
        self.submission.status = ContractorProgressSubmission.Status.SUBMITTED
        self.submission.save()
        self._auth(self.reviewer)
        response = self.client.post(
            f"/api/contractors/progress-submissions/{self.submission.pk}/review/",
            {"decision": "maybe"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cannot_review_draft_submission(self):
        self._auth(self.reviewer)
        response = self.client.post(
            f"/api/contractors/progress-submissions/{self.submission.pk}/review/",
            {"decision": "approved"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_returned_submission_can_be_resubmitted(self):
        self.submission.status = ContractorProgressSubmission.Status.RETURNED
        self.submission.save()
        self._auth(self.manager)
        response = self.client.post(
            f"/api/contractors/progress-submissions/{self.submission.pk}/submit/"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.submission.refresh_from_db()
        self.assertEqual(
            self.submission.status,
            ContractorProgressSubmission.Status.SUBMITTED,
        )

    # ------------------------------------------------------------------ #
    # Edit/delete locked after submission
    # ------------------------------------------------------------------ #

    def test_cannot_edit_submitted_submission(self):
        self.submission.status = ContractorProgressSubmission.Status.SUBMITTED
        self.submission.save()
        self._auth(self.manager)
        response = self.client.patch(
            f"/api/contractors/progress-submissions/{self.submission.pk}/",
            {"description": "Changed"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cannot_delete_submitted_submission(self):
        self.submission.status = ContractorProgressSubmission.Status.SUBMITTED
        self.submission.save()
        self._auth(self.manager)
        response = self.client.delete(
            f"/api/contractors/progress-submissions/{self.submission.pk}/"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    # ------------------------------------------------------------------ #
    # Filtering
    # ------------------------------------------------------------------ #

    def test_filter_by_contract(self):
        self._auth(self.manager)
        response = self.client.get(
            "/api/contractors/progress-submissions/",
            {"contract": str(self.contract.pk)},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [s["id"] for s in response.data["data"]["results"]]
        self.assertIn(str(self.submission.pk), ids)

    def test_filter_by_project(self):
        self._auth(self.manager)
        response = self.client.get(
            "/api/contractors/progress-submissions/",
            {"project": str(self.project.pk)},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(response.data["data"]["results"]), 1)
