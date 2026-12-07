import uuid
from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import AccessPermission, Role, RoleAssignment
from apps.audit.models import AuditAction, AuditLog
from apps.contractors.models import Contract
from apps.finance.models import (ApprovalDefinition, BudgetCategory, BudgetRevision,
                                 ApprovalDecision, ApprovalRequest, ContractorPayment,
                                 Expense, PaymentRequest, ProjectBudget)
from apps.organizations.models import Organization
from apps.projects.models import (Contractor, Development, DevelopmentPhase, Project,
                                  ProjectCategory, ProjectContractor)


class FinanceWorkflowAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.client = APIClient()
        self.officer = User.objects.create_user(username="finance-officer", password="Pass-2026-Strong!")
        self.viewer = User.objects.create_user(username="finance-viewer", password="Pass-2026-Strong!")
        self.outsider = User.objects.create_user(username="finance-outsider", password="Pass-2026-Strong!")
        self.second_reviewer = User.objects.create_user(username="finance-second-reviewer", password="Pass-2026-Strong!")
        self.organization = Organization.objects.create(name="Finance Org", code="finance-org")
        development = Development.objects.create(organization=self.organization, name="Housing", code="housing")
        phase = DevelopmentPhase.objects.create(development=development, name="Phase 1", code="phase-1", sequence=1)
        project_category = ProjectCategory.objects.create(organization=self.organization, name="Housing", code="housing")
        self.project = Project.objects.create(organization=self.organization, development_phase=phase, category=project_category, name="Block A", code="block-a", approved_budget="100000.00")
        self.budget_category = BudgetCategory.objects.create(organization=self.organization, code="materials", name="Materials")
        finance_role = Role.objects.create(code="test-finance", name="Test Finance")
        finance_role.permissions.add(*AccessPermission.objects.filter(code__in=("finance-view", "finance-manage", "budgets-approve", "payments-approve")))
        RoleAssignment.objects.create(user=self.officer, role=finance_role, organization=self.organization)
        view_role = Role.objects.create(code="test-finance-view", name="Test Finance Viewer")
        view_role.permissions.add(AccessPermission.objects.get(code="finance-view"))
        RoleAssignment.objects.create(user=self.viewer, role=view_role, organization=self.organization)
        reviewer_role = Role.objects.create(code="test-approval-reviewer", name="Test Approval Reviewer")
        reviewer_role.permissions.add(AccessPermission.objects.get(code="approvals-review"))
        RoleAssignment.objects.create(user=self.second_reviewer, role=reviewer_role, organization=self.organization)
        for record_type, permission in (
            ("budget", "budgets-approve"),
            ("budget_revision", "budgets-approve"),
            ("expense", "payments-approve"),
            ("payment_request", "payments-approve"),
        ):
            ApprovalDefinition.objects.create(
                organization=self.organization,
                name=f"Default {record_type} route",
                record_type=record_type,
                approver_permission=permission,
                approval_level=1,
            )

    def auth(self, user):
        self.client.force_authenticate(user=user)

    def test_budget_categories_budget_approval_and_revision_audit(self):
        self.auth(self.officer)
        category = self.client.post("/api/finance/budget-categories/", {"organization": str(self.organization.pk), "code": "labour", "name": "Labour"}, format="json")
        self.assertEqual(category.status_code, status.HTTP_201_CREATED, category.data)
        response = self.client.post("/api/finance/budgets/", {"project": str(self.project.pk), "original_amount": "100000.00"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        budget_id = response.data["data"]["id"]
        line = self.client.post("/api/finance/budget-lines/", {"budget": budget_id, "category": str(self.budget_category.pk), "amount": "60000.00"}, format="json")
        self.assertEqual(line.status_code, status.HTTP_201_CREATED, line.data)
        submitted_budget = self.client.post(f"/api/finance/budgets/{budget_id}/submit/", {}, format="json")
        self.assertEqual(submitted_budget.status_code, status.HTTP_200_OK, submitted_budget.data)
        approved = self.client.post(f"/api/finance/budgets/{budget_id}/approve/", {}, format="json")
        self.assertEqual(approved.status_code, status.HTTP_200_OK, approved.data)
        self.project.refresh_from_db()
        self.assertEqual(self.project.approved_budget, 100000)
        revision = self.client.post("/api/finance/budget-revisions/", {"budget": budget_id, "revised_amount": "120000.00", "reason": "Approved scope change"}, format="json")
        self.assertEqual(revision.status_code, status.HTTP_201_CREATED, revision.data)
        self.assertEqual(ProjectBudget.objects.get(pk=budget_id).current_amount, 100000)
        revision_id = revision.data["data"]["id"]
        decision = self.client.post(f"/api/finance/budget-revisions/{revision_id}/approve/", {"decision_note": "Approved"}, format="json")
        self.assertEqual(decision.status_code, status.HTTP_200_OK, decision.data)
        self.assertEqual(ProjectBudget.objects.get(pk=budget_id).current_amount, 120000)
        self.project.refresh_from_db()
        self.assertEqual(self.project.approved_budget, 120000)
        self.assertTrue(AuditLog.objects.filter(project_id=self.project.pk).exists())

    def test_expense_submission_approval_and_scope(self):
        self.auth(self.officer)
        response = self.client.post("/api/finance/expenses/", {"project": str(self.project.pk), "category": str(self.budget_category.pk), "description": "Cement delivery", "amount": "2500.00", "incurred_on": date.today().isoformat()}, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        expense_id = response.data["data"]["id"]
        submitted = self.client.post(f"/api/finance/expenses/{expense_id}/submit/", {}, format="json")
        self.assertEqual(submitted.status_code, status.HTTP_200_OK, submitted.data)
        approved = self.client.post(f"/api/finance/expenses/{expense_id}/approve/", {}, format="json")
        self.assertEqual(approved.status_code, status.HTTP_200_OK, approved.data)
        self.assertEqual(Expense.objects.get(pk=expense_id).status, Expense.Status.APPROVED)
        over_budget = self.client.post("/api/finance/expenses/", {"project": str(self.project.pk), "category": str(self.budget_category.pk), "description": "Over budget", "amount": "100001.00", "incurred_on": date.today().isoformat()}, format="json")
        self.assertEqual(over_budget.status_code, status.HTTP_201_CREATED, over_budget.data)
        over_budget_id = over_budget.data["data"]["id"]
        self.client.post(f"/api/finance/expenses/{over_budget_id}/submit/", {}, format="json")
        rejected = self.client.post(f"/api/finance/expenses/{over_budget_id}/approve/", {}, format="json")
        self.assertEqual(rejected.status_code, status.HTTP_400_BAD_REQUEST)
        self.auth(self.viewer)
        self.assertEqual(self.client.get("/api/finance/expenses/").status_code, status.HTTP_200_OK)
        self.auth(self.outsider)
        self.assertEqual(self.client.get("/api/finance/expenses/").status_code, status.HTTP_403_FORBIDDEN)

    def make_contract(self):
        contractor = Contractor.objects.create(organization=self.organization, name="BuildCo", code="buildco")
        assignment = ProjectContractor.objects.create(project=self.project, contractor=contractor, role_title="Main contractor")
        return Contract.objects.create(assignment=assignment, contract_number="CON-001", value="50000.00", status=Contract.Status.ACTIVE)

    def test_payment_request_approval_and_contractor_payment_record(self):
        contract = self.make_contract()
        self.auth(self.officer)
        response = self.client.post("/api/finance/payment-requests/", {
            "project": str(self.project.pk), "category": str(self.budget_category.pk), "contract": str(contract.pk),
            "payee_name": "BuildCo", "invoice_reference": "INV-10", "description": "Monthly works claim",
            "amount": "3000.00", "requested_on": date.today().isoformat(),
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        request_id = response.data["data"]["id"]
        self.assertEqual(self.client.post(f"/api/finance/payment-requests/{request_id}/submit/", {}, format="json").status_code, status.HTTP_200_OK)
        approved = self.client.post(f"/api/finance/payment-requests/{request_id}/approve/", {}, format="json")
        self.assertEqual(approved.status_code, status.HTTP_200_OK, approved.data)
        payment = self.client.post("/api/finance/contractor-payments/", {
            "payment_request": request_id, "contract": str(contract.pk), "amount": "3000.00",
            "paid_on": date.today().isoformat(), "payment_reference": "BANK-REF-1",
        }, format="json")
        self.assertEqual(payment.status_code, status.HTTP_201_CREATED, payment.data)
        self.assertEqual(ContractorPayment.objects.get().amount, 3000)
        self.assertEqual(PaymentRequest.objects.get(pk=request_id).status, PaymentRequest.Status.PAID)
        payment_id = payment.data["data"]["id"]
        self.assertIn(self.client.patch(f"/api/finance/contractor-payments/{payment_id}/", {"amount": "2000.00"}, format="json").status_code, (status.HTTP_403_FORBIDDEN, status.HTTP_405_METHOD_NOT_ALLOWED))
        self.assertIn(self.client.delete(f"/api/finance/contractor-payments/{payment_id}/").status_code, (status.HTTP_403_FORBIDDEN, status.HTTP_405_METHOD_NOT_ALLOWED))
        self.assertEqual(ContractorPayment.objects.get(pk=payment_id).amount, 3000)
        contract_limit_request = self.client.post("/api/finance/payment-requests/", {
            "project": str(self.project.pk), "category": str(self.budget_category.pk), "contract": str(contract.pk),
            "payee_name": "BuildCo", "description": "Final claim", "amount": "48000.00",
            "requested_on": date.today().isoformat(),
        }, format="json")
        self.assertEqual(contract_limit_request.status_code, status.HTTP_201_CREATED, contract_limit_request.data)
        limit_id = contract_limit_request.data["data"]["id"]
        self.client.post(f"/api/finance/payment-requests/{limit_id}/submit/", {}, format="json")
        over_contract = self.client.post(f"/api/finance/payment-requests/{limit_id}/approve/", {}, format="json")
        self.assertEqual(over_contract.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.client.post("/api/finance/contractor-payments/", {
            "payment_request": request_id, "contract": str(contract.pk), "amount": "3000.00",
            "paid_on": date.today().isoformat(), "payment_reference": "BANK-REF-2",
        }, format="json").status_code, status.HTTP_400_BAD_REQUEST)
        contract_boundary_request = self.client.post("/api/finance/payment-requests/", {
            "project": str(self.project.pk), "category": str(self.budget_category.pk), "contract": str(contract.pk),
            "payee_name": "BuildCo", "description": "Remaining contract balance", "amount": "47000.00",
            "requested_on": date.today().isoformat(),
        }, format="json")
        self.assertEqual(contract_boundary_request.status_code, status.HTTP_201_CREATED, contract_boundary_request.data)
        boundary_id = contract_boundary_request.data["data"]["id"]
        self.assertEqual(
            self.client.post(
                f"/api/finance/payment-requests/{boundary_id}/submit/", {}, format="json"
            ).status_code,
            status.HTTP_200_OK,
        )
        boundary_approval = self.client.post(
            f"/api/finance/payment-requests/{boundary_id}/approve/", {}, format="json"
        )
        self.assertEqual(boundary_approval.status_code, status.HTTP_200_OK, boundary_approval.data)

    def test_scoped_finance_manager_can_only_read_and_write_assigned_project_records(self):
        other_project = Project.objects.create(
            organization=self.organization,
            development_phase=self.project.development_phase,
            category=self.project.category,
            name="Other Scoped Finance Project",
            code="other-scoped-finance",
        )
        own_budget = ProjectBudget.objects.create(
            project=self.project,
            original_amount="100000.00",
            current_amount="100000.00",
        )
        other_budget = ProjectBudget.objects.create(
            project=other_project,
            original_amount="100000.00",
            current_amount="100000.00",
        )
        own_expense = Expense.objects.create(
            project=self.project,
            category=self.budget_category,
            description="Assigned project expense",
            amount="100.00",
            incurred_on=date.today(),
        )
        other_expense = Expense.objects.create(
            project=other_project,
            category=self.budget_category,
            description="Unassigned project expense",
            amount="100.00",
            incurred_on=date.today(),
        )
        scoped_manager = get_user_model().objects.create_user(
            username="scoped-finance-manager",
            password="Pass-2026-Strong!",
        )
        manager_role = Role.objects.create(
            code="test-scoped-finance-manager",
            name="Test Scoped Finance Manager",
        )
        manager_role.permissions.add(AccessPermission.objects.get(code="finance-manage"))
        RoleAssignment.objects.create(
            user=scoped_manager,
            role=manager_role,
            organization=self.organization,
            project_id=self.project.pk,
        )

        self.auth(scoped_manager)
        budgets = self.client.get("/api/finance/budgets/?page_size=100")
        expenses = self.client.get("/api/finance/expenses/?page_size=100")
        scoped_expenses = self.client.get(
            f"/api/finance/expenses/?project={self.project.pk}&page_size=100"
        )

        self.assertEqual(budgets.status_code, status.HTTP_200_OK, budgets.data)
        self.assertEqual(
            {row["id"] for row in budgets.data["data"]["results"]},
            {str(own_budget.pk)},
        )
        self.assertEqual(expenses.status_code, status.HTTP_200_OK, expenses.data)
        self.assertEqual(
            {row["id"] for row in expenses.data["data"]["results"]},
            {str(own_expense.pk)},
        )
        self.assertEqual(
            scoped_expenses.status_code,
            status.HTTP_200_OK,
            scoped_expenses.data,
        )
        self.assertEqual(
            {row["id"] for row in scoped_expenses.data["data"]["results"]},
            {str(own_expense.pk)},
        )
        self.assertEqual(
            self.client.get(f"/api/finance/expenses/{other_expense.pk}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.get(f"/api/finance/budgets/{other_budget.pk}/").status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            self.client.post("/api/finance/expenses/", {
                "project": str(other_project.pk),
                "category": str(self.budget_category.pk),
                "description": "Out-of-scope write",
                "amount": "100.00",
                "incurred_on": date.today().isoformat(),
            }, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_payment_submitter_cannot_approve_and_approver_cannot_submit(self):
        submitter = get_user_model().objects.create_user(
            username="payment-submitter",
            password="Pass-2026-Strong!",
        )
        submitter_role = Role.objects.create(
            code="test-payment-submitter",
            name="Test Payment Submitter",
        )
        submitter_role.permissions.add(AccessPermission.objects.get(code="payments-submit"))
        RoleAssignment.objects.create(
            user=submitter,
            role=submitter_role,
            organization=self.organization,
            project_id=self.project.pk,
        )
        approver_role = Role.objects.create(
            code="test-payment-approver",
            name="Test Payment Approver",
        )
        approver_role.permissions.add(AccessPermission.objects.get(code="payments-approve"))
        RoleAssignment.objects.create(
            user=self.second_reviewer,
            role=approver_role,
            organization=self.organization,
            project_id=self.project.pk,
        )

        self.auth(submitter)
        empty_approval_queue = self.client.get("/api/finance/approval-requests/?page_size=100")
        self.assertEqual(empty_approval_queue.status_code, status.HTTP_200_OK, empty_approval_queue.data)
        self.assertEqual(empty_approval_queue.data["data"]["count"], 0)
        categories = self.client.get(
            f"/api/finance/budget-categories/?organization={self.organization.pk}&page_size=100"
        )
        self.assertEqual(categories.status_code, status.HTTP_200_OK, categories.data)
        self.assertEqual(categories.data["data"]["count"], 1)
        payment_request = self.client.post("/api/finance/payment-requests/", {
            "project": str(self.project.pk),
            "category": str(self.budget_category.pk),
            "payee_name": "Supplier",
            "description": "Role separation check",
            "amount": "1000.00",
            "requested_on": date.today().isoformat(),
        }, format="json")
        self.assertEqual(payment_request.status_code, status.HTTP_201_CREATED, payment_request.data)
        request_id = payment_request.data["data"]["id"]
        self.assertEqual(
            self.client.post(
                f"/api/finance/payment-requests/{request_id}/submit/", {}, format="json"
            ).status_code,
            status.HTTP_200_OK,
        )
        approval_requests = self.client.get("/api/finance/approval-requests/?page_size=100")
        self.assertEqual(approval_requests.status_code, status.HTTP_200_OK, approval_requests.data)
        visible_request = approval_requests.data["data"]["results"][0]
        self.assertEqual(visible_request["requested_by"], submitter.pk)
        self.assertFalse(visible_request["can_decide"])
        self.assertTrue(visible_request["can_cancel"])
        self.assertEqual(
            self.client.post(
                f"/api/finance/payment-requests/{request_id}/approve/", {}, format="json"
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.auth(self.second_reviewer)
        self.assertEqual(
            self.client.get("/api/finance/expenses/?page_size=100").status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.post("/api/finance/payment-requests/", {
                "project": str(self.project.pk),
                "category": str(self.budget_category.pk),
                "payee_name": "Supplier",
                "description": "Approver cannot submit",
                "amount": "1000.00",
                "requested_on": date.today().isoformat(),
            }, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        approved = self.client.post(
            f"/api/finance/payment-requests/{request_id}/approve/", {}, format="json"
        )
        self.assertEqual(approved.status_code, status.HTTP_200_OK, approved.data)

    def test_budget_approver_can_read_budget_records_within_assigned_project(self):
        project_budget = ProjectBudget.objects.create(
            project=self.project,
            original_amount="100000.00",
            current_amount="100000.00",
        )
        budget_approver = get_user_model().objects.create_user(
            username="budget-approver",
            password="Pass-2026-Strong!",
        )
        approver_role = Role.objects.create(
            code="test-budget-approver",
            name="Test Budget Approver",
        )
        approver_role.permissions.add(AccessPermission.objects.get(code="budgets-approve"))
        RoleAssignment.objects.create(
            user=budget_approver,
            role=approver_role,
            organization=self.organization,
            project_id=self.project.pk,
        )

        self.auth(budget_approver)
        budgets = self.client.get(
            f"/api/finance/budgets/?project={self.project.pk}&page_size=100"
        )
        categories = self.client.get(
            f"/api/finance/budget-categories/?organization={self.organization.pk}"
        )

        self.assertEqual(budgets.status_code, status.HTTP_200_OK, budgets.data)
        self.assertEqual(
            {row["id"] for row in budgets.data["data"]["results"]},
            {str(project_budget.pk)},
        )
        self.assertEqual(categories.status_code, status.HTTP_200_OK, categories.data)
        self.assertEqual(categories.data["data"]["count"], 1)

    def test_project_budget_cap_combines_approved_expenses_and_payment_requests(self):
        ProjectBudget.objects.create(
            project=self.project,
            original_amount="100000.00",
            current_amount="100000.00",
            status=ProjectBudget.Status.APPROVED,
        )
        Expense.objects.create(
            project=self.project,
            category=self.budget_category,
            description="Existing approved expense",
            amount="60000.00",
            incurred_on=date.today(),
            status=Expense.Status.APPROVED,
            created_by=self.officer,
        )
        PaymentRequest.objects.create(
            project=self.project,
            category=self.budget_category,
            payee_name="Existing supplier",
            description="Existing approved request",
            amount="30000.00",
            requested_on=date.today(),
            status=PaymentRequest.Status.APPROVED,
            requested_by=self.officer,
        )
        self.auth(self.officer)
        boundary_request = self.client.post("/api/finance/payment-requests/", {
            "project": str(self.project.pk),
            "category": str(self.budget_category.pk),
            "payee_name": "Supplier",
            "description": "Exact remaining approved budget",
            "amount": "10000.00",
            "requested_on": date.today().isoformat(),
        }, format="json")
        self.assertEqual(boundary_request.status_code, status.HTTP_201_CREATED, boundary_request.data)
        boundary_id = boundary_request.data["data"]["id"]
        self.assertEqual(
            self.client.post(
                f"/api/finance/payment-requests/{boundary_id}/submit/", {}, format="json"
            ).status_code,
            status.HTTP_200_OK,
        )
        boundary_approval = self.client.post(
            f"/api/finance/payment-requests/{boundary_id}/approve/", {}, format="json"
        )
        self.assertEqual(boundary_approval.status_code, status.HTTP_200_OK, boundary_approval.data)

        excess_request = self.client.post("/api/finance/payment-requests/", {
            "project": str(self.project.pk),
            "category": str(self.budget_category.pk),
            "payee_name": "Supplier",
            "description": "One pesewa above approved budget",
            "amount": "0.01",
            "requested_on": date.today().isoformat(),
        }, format="json")
        self.assertEqual(excess_request.status_code, status.HTTP_201_CREATED, excess_request.data)
        excess_id = excess_request.data["data"]["id"]
        self.assertEqual(
            self.client.post(
                f"/api/finance/payment-requests/{excess_id}/submit/", {}, format="json"
            ).status_code,
            status.HTTP_200_OK,
        )
        excess_approval = self.client.post(
            f"/api/finance/payment-requests/{excess_id}/approve/", {}, format="json"
        )
        self.assertEqual(excess_approval.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            PaymentRequest.objects.get(pk=excess_id).status,
            PaymentRequest.Status.SUBMITTED,
        )
        self.assertEqual(
            ApprovalDecision.objects.filter(
                step__approval_request__object_id=excess_id,
            ).count(),
            0,
        )

    def test_approval_definitions_require_configuration_permission(self):
        configure = Role.objects.create(code="test-approval-config", name="Approval Configurator")
        configure.permissions.add(AccessPermission.objects.get(code="approvals-configure"))
        RoleAssignment.objects.create(user=self.officer, role=configure, organization=self.organization)
        self.auth(self.officer)
        response = self.client.post("/api/finance/approval-definitions/", {
            "organization": str(self.organization.pk), "name": "High value payments", "record_type": "payment_request",
            "minimum_amount": "5000.00", "maximum_amount": "50000.00", "approver_permission": "payments-approve", "approval_level": 1,
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertTrue(ApprovalDefinition.objects.filter(organization=self.organization, is_active=True).exists())
        self.auth(self.viewer)
        self.assertEqual(self.client.get("/api/finance/approval-definitions/").status_code, status.HTTP_403_FORBIDDEN)

    def test_cross_organization_category_and_budget_amount_mismatch_are_rejected(self):
        self.auth(self.officer)
        other = Organization.objects.create(name="Other Finance Org", code="other-finance")
        foreign_category = BudgetCategory.objects.create(organization=other, code="foreign", name="Foreign")
        budget = self.client.post("/api/finance/budgets/", {"project": str(self.project.pk), "original_amount": "100000.00"}, format="json")
        line = self.client.post("/api/finance/budget-lines/", {"budget": budget.data["data"]["id"], "category": str(foreign_category.pk), "amount": "1.00"}, format="json")
        self.assertEqual(line.status_code, status.HTTP_400_BAD_REQUEST)
        mismatch = self.client.post("/api/finance/budgets/", {"project": str(self.project.pk), "original_amount": "99999.00"}, format="json")
        self.assertEqual(mismatch.status_code, status.HTTP_400_BAD_REQUEST)

    def test_approval_request_advances_by_configured_level_and_keeps_decision_history(self):
        ApprovalDefinition.objects.create(
            organization=self.organization,
            name="Second payment review",
            record_type="payment_request",
            minimum_amount="0.00",
            approver_permission="approvals-review",
            approval_level=2,
        )
        self.auth(self.officer)
        response = self.client.post("/api/finance/payment-requests/", {
            "project": str(self.project.pk),
            "category": str(self.budget_category.pk),
            "payee_name": "BuildCo",
            "description": "Two-level payment review",
            "amount": "3000.00",
            "requested_on": date.today().isoformat(),
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        payment_request_id = response.data["data"]["id"]
        submitted = self.client.post(
            f"/api/finance/payment-requests/{payment_request_id}/submit/", {}, format="json"
        )
        self.assertEqual(submitted.status_code, status.HTTP_200_OK, submitted.data)
        approval_request = ApprovalRequest.objects.get(object_id=payment_request_id)

        first_decision = self.client.post(
            f"/api/finance/approval-requests/{approval_request.pk}/approve/",
            {"comment": "First review complete."},
            format="json",
        )
        self.assertEqual(first_decision.status_code, status.HTTP_200_OK, first_decision.data)
        self.assertEqual(first_decision.data["data"]["status"], ApprovalRequest.Status.UNDER_REVIEW)
        self.assertEqual(first_decision.data["data"]["current_level"], 2)
        self.assertEqual(PaymentRequest.objects.get(pk=payment_request_id).status, PaymentRequest.Status.SUBMITTED)
        reviewer_queue = self.client.get("/api/finance/approval-requests/?page_size=100")
        self.assertEqual(reviewer_queue.status_code, status.HTTP_200_OK, reviewer_queue.data)
        visible_request = reviewer_queue.data["data"]["results"][0]
        self.assertFalse(visible_request["can_decide"])
        self.assertFalse(visible_request["can_cancel"])
        self.assertEqual(
            self.client.post(
                f"/api/finance/approval-requests/{approval_request.pk}/cancel/",
                {"comment": "No longer needed."},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.auth(self.viewer)
        self.assertEqual(
            self.client.post(
                f"/api/finance/approval-requests/{approval_request.pk}/approve/",
                {},
                format="json",
            ).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.auth(self.second_reviewer)
        reviewer_queue = self.client.get("/api/finance/approval-requests/?page_size=100")
        self.assertEqual(reviewer_queue.status_code, status.HTTP_200_OK, reviewer_queue.data)
        self.assertTrue(reviewer_queue.data["data"]["results"][0]["can_decide"])
        second_decision = self.client.post(
            f"/api/finance/approval-requests/{approval_request.pk}/approve/",
            {"comment": "Second review complete."},
            format="json",
        )
        self.assertEqual(second_decision.status_code, status.HTTP_200_OK, second_decision.data)
        self.assertEqual(second_decision.data["data"]["status"], ApprovalRequest.Status.APPROVED)
        self.assertEqual(PaymentRequest.objects.get(pk=payment_request_id).status, PaymentRequest.Status.APPROVED)
        self.assertEqual(ApprovalDecision.objects.filter(step__approval_request=approval_request).count(), 2)

        decisions = self.client.get(
            f"/api/finance/approval-decisions/?approval_request={approval_request.pk}"
        )
        self.assertEqual(decisions.status_code, status.HTTP_200_OK, decisions.data)
        self.assertEqual(decisions.data["data"]["count"], 2)

    def test_submit_fails_without_matching_definition_and_leaves_record_draft(self):
        ApprovalDefinition.objects.filter(
            organization=self.organization,
            record_type="expense",
        ).update(maximum_amount="1000.00")
        self.auth(self.officer)
        response = self.client.post("/api/finance/expenses/", {
            "project": str(self.project.pk),
            "category": str(self.budget_category.pk),
            "description": "Expense without matching rule",
            "amount": "2500.00",
            "incurred_on": date.today().isoformat(),
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        expense_id = response.data["data"]["id"]
        submitted = self.client.post(
            f"/api/finance/expenses/{expense_id}/submit/", {}, format="json"
        )
        self.assertEqual(submitted.status_code, status.HTTP_400_BAD_REQUEST, submitted.data)
        self.assertEqual(Expense.objects.get(pk=expense_id).status, Expense.Status.DRAFT)
        self.assertFalse(ApprovalRequest.objects.filter(object_id=expense_id).exists())

    def test_requester_can_cancel_before_review_and_source_returns_to_draft(self):
        self.auth(self.officer)
        response = self.client.post("/api/finance/expenses/", {
            "project": str(self.project.pk),
            "category": str(self.budget_category.pk),
            "description": "Expense to cancel",
            "amount": "2500.00",
            "incurred_on": date.today().isoformat(),
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        expense_id = response.data["data"]["id"]
        submitted = self.client.post(
            f"/api/finance/expenses/{expense_id}/submit/", {}, format="json"
        )
        self.assertEqual(submitted.status_code, status.HTTP_200_OK, submitted.data)
        approval_request = ApprovalRequest.objects.get(object_id=expense_id)

        cancelled = self.client.post(
            f"/api/finance/approval-requests/{approval_request.pk}/cancel/",
            {"comment": "Duplicate entry."},
            format="json",
        )
        self.assertEqual(cancelled.status_code, status.HTTP_200_OK, cancelled.data)
        self.assertEqual(cancelled.data["data"]["status"], ApprovalRequest.Status.CANCELLED)
        self.assertEqual(cancelled.data["data"]["cancellation_note"], "Duplicate entry.")
        self.assertEqual(Expense.objects.get(pk=expense_id).status, Expense.Status.DRAFT)

    def test_requester_can_cancel_a_budget_revision(self):
        self.auth(self.officer)
        budget = self.client.post("/api/finance/budgets/", {
            "project": str(self.project.pk),
            "original_amount": "100000.00",
        }, format="json")
        self.assertEqual(budget.status_code, status.HTTP_201_CREATED, budget.data)
        budget_id = budget.data["data"]["id"]
        self.assertEqual(
            self.client.post(
                f"/api/finance/budgets/{budget_id}/submit/", {}, format="json"
            ).status_code,
            status.HTTP_200_OK,
        )
        self.assertEqual(
            self.client.post(
                f"/api/finance/budgets/{budget_id}/approve/", {}, format="json"
            ).status_code,
            status.HTTP_200_OK,
        )
        revision = self.client.post("/api/finance/budget-revisions/", {
            "budget": budget_id,
            "revised_amount": "110000.00",
            "reason": "Scope adjustment",
        }, format="json")
        self.assertEqual(revision.status_code, status.HTTP_201_CREATED, revision.data)
        revision_id = revision.data["data"]["id"]
        approval_request = ApprovalRequest.objects.get(object_id=revision_id)

        cancelled = self.client.post(
            f"/api/finance/approval-requests/{approval_request.pk}/cancel/",
            {"comment": "Revision withdrawn."},
            format="json",
        )
        self.assertEqual(cancelled.status_code, status.HTTP_200_OK, cancelled.data)
        self.assertEqual(
            BudgetRevision.objects.get(pk=revision_id).status,
            BudgetRevision.Status.CANCELLED,
        )

    def test_financial_summary_reports_approved_spend_and_reserved_payments(self):
        budget = ProjectBudget.objects.create(
            project=self.project,
            original_amount="100000.00",
            current_amount="120000.00",
            status=ProjectBudget.Status.APPROVED,
        )
        BudgetRevision.objects.create(
            budget=budget,
            previous_amount="100000.00",
            revised_amount="120000.00",
            reason="Approved scope increase",
            status=BudgetRevision.Status.APPROVED,
            requested_by=self.officer,
        )
        Expense.objects.create(
            project=self.project,
            category=self.budget_category,
            description="Approved site expense",
            amount="5000.00",
            incurred_on=date.today(),
            status=Expense.Status.APPROVED,
            created_by=self.officer,
        )
        contract = self.make_contract()
        paid_request = PaymentRequest.objects.create(
            project=self.project,
            category=self.budget_category,
            contract=contract,
            payee_name="BuildCo",
            description="Recorded contractor payment",
            amount="3000.00",
            requested_on=date.today(),
            status=PaymentRequest.Status.PAID,
            requested_by=self.officer,
        )
        ContractorPayment.objects.create(
            payment_request=paid_request,
            contract=contract,
            amount="3000.00",
            paid_on=date.today(),
            payment_reference="FIN-SUMMARY-001",
            recorded_by=self.officer,
        )
        PaymentRequest.objects.create(
            project=self.project,
            category=self.budget_category,
            payee_name="Approved supplier",
            description="Approved but unpaid",
            amount="10000.00",
            requested_on=date.today(),
            status=PaymentRequest.Status.APPROVED,
            requested_by=self.officer,
        )
        PaymentRequest.objects.create(
            project=self.project,
            category=self.budget_category,
            payee_name="Pending supplier",
            description="Awaiting approval",
            amount="2000.00",
            requested_on=date.today(),
            status=PaymentRequest.Status.SUBMITTED,
            requested_by=self.officer,
        )

        self.auth(self.officer)
        response = self.client.get("/api/finance/summaries/?page_size=100")

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["data"]["count"], 1)
        summary = response.data["data"]["results"][0]
        self.assertEqual(summary["currency"], "GHS")
        self.assertEqual(summary["original_approved_budget"], "100000.00")
        self.assertEqual(summary["approved_revision_count"], 1)
        self.assertEqual(summary["approved_revision_adjustment"], "20000.00")
        self.assertEqual(summary["current_approved_budget"], "120000.00")
        self.assertEqual(summary["approved_expenses"], "5000.00")
        self.assertEqual(summary["contractor_payments_recorded"], "3000.00")
        self.assertEqual(summary["total_recorded_expenditure"], "8000.00")
        self.assertEqual(summary["pending_payment_request_count"], 1)
        self.assertEqual(summary["pending_payment_request_amount"], "2000.00")
        self.assertEqual(summary["approved_unpaid_payment_request_count"], 1)
        self.assertEqual(summary["approved_unpaid_payment_request_amount"], "10000.00")
        self.assertEqual(summary["remaining_budget"], "102000.00")
        self.assertEqual(summary["budget_utilization_percentage"], "15.00")

    def test_financial_summary_and_audit_history_respect_project_scope(self):
        other_project = Project.objects.create(
            organization=self.organization,
            development_phase=self.project.development_phase,
            category=self.project.category,
            name="Other Finance Project",
            code="other-finance-project",
        )
        scoped_user = get_user_model().objects.create_user(
            username="scoped-finance-viewer",
            password="Pass-2026-Strong!",
        )
        scoped_role = Role.objects.create(
            code="test-scoped-finance-view",
            name="Test Scoped Finance View",
        )
        scoped_role.permissions.add(AccessPermission.objects.get(code="finance-view"))
        RoleAssignment.objects.create(
            user=scoped_user,
            role=scoped_role,
            organization=self.organization,
            project_id=self.project.pk,
        )
        matching_event = AuditLog.objects.create(
            action=AuditAction.STATUS_CHANGE,
            entity_type="finance.expense",
            entity_id=str(uuid.uuid4()),
            organization_id=self.organization.pk,
            project_id=self.project.pk,
            summary="Approved a project expense.",
        )
        other_project_event = AuditLog.objects.create(
            action=AuditAction.STATUS_CHANGE,
            entity_type="finance.expense",
            entity_id=str(uuid.uuid4()),
            organization_id=self.organization.pk,
            project_id=other_project.pk,
            summary="Approved another project expense.",
        )
        organization_event = AuditLog.objects.create(
            action=AuditAction.CREATE,
            entity_type="finance.approvaldefinition",
            entity_id=str(uuid.uuid4()),
            organization_id=self.organization.pk,
            summary="Created a finance approval rule.",
        )
        unrelated_event = AuditLog.objects.create(
            action=AuditAction.UPDATE,
            entity_type="projects.project",
            entity_id=str(self.project.pk),
            organization_id=self.organization.pk,
            project_id=self.project.pk,
            summary="Updated project details.",
        )

        self.auth(scoped_user)
        summaries = self.client.get("/api/finance/summaries/?page_size=100")
        audit_history = self.client.get("/api/finance/audit-history/?page_size=100")

        self.assertEqual(summaries.status_code, status.HTTP_200_OK, summaries.data)
        self.assertEqual(summaries.data["data"]["count"], 1)
        self.assertEqual(
            summaries.data["data"]["results"][0]["project_id"],
            str(self.project.pk),
        )
        self.assertEqual(
            summaries.data["data"]["results"][0]["current_approved_budget"],
            "0.00",
        )
        self.assertIsNone(
            summaries.data["data"]["results"][0]["budget_utilization_percentage"]
        )
        self.assertEqual(audit_history.status_code, status.HTTP_200_OK, audit_history.data)
        event_ids = {
            event["id"] for event in audit_history.data["data"]["results"]
        }
        self.assertEqual(event_ids, {str(matching_event.pk)})
        self.assertNotIn(str(other_project_event.pk), event_ids)
        self.assertNotIn(str(organization_event.pk), event_ids)
        self.assertNotIn(str(unrelated_event.pk), event_ids)

        self.auth(self.officer)
        organization_history = self.client.get(
            "/api/finance/audit-history/?page_size=100"
        )
        self.assertEqual(
            organization_history.status_code,
            status.HTTP_200_OK,
            organization_history.data,
        )
        organization_event_ids = {
            event["id"] for event in organization_history.data["data"]["results"]
        }
        self.assertEqual(
            organization_event_ids,
            {
                str(matching_event.pk),
                str(other_project_event.pk),
                str(organization_event.pk),
            },
        )

        self.auth(self.outsider)
        self.assertEqual(
            self.client.get("/api/finance/summaries/").status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.get("/api/finance/audit-history/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_returned_expense_can_be_revised_and_resubmitted_with_history(self):
        self.auth(self.officer)
        response = self.client.post("/api/finance/expenses/", {
            "project": str(self.project.pk),
            "category": str(self.budget_category.pk),
            "description": "Expense to revise",
            "amount": "2500.00",
            "incurred_on": date.today().isoformat(),
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        expense_id = response.data["data"]["id"]
        submitted = self.client.post(
            f"/api/finance/expenses/{expense_id}/submit/", {}, format="json"
        )
        self.assertEqual(submitted.status_code, status.HTTP_200_OK, submitted.data)
        first_request = ApprovalRequest.objects.get(object_id=expense_id)

        returned = self.client.post(
            f"/api/finance/approval-requests/{first_request.pk}/return/",
            {"comment": "Attach the missing invoice."},
            format="json",
        )
        self.assertEqual(returned.status_code, status.HTTP_200_OK, returned.data)
        self.assertEqual(Expense.objects.get(pk=expense_id).status, Expense.Status.RETURNED)

        updated = self.client.patch(
            f"/api/finance/expenses/{expense_id}/",
            {"description": "Revised expense with invoice"},
            format="json",
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK, updated.data)
        resubmitted = self.client.post(
            f"/api/finance/expenses/{expense_id}/submit/", {}, format="json"
        )
        self.assertEqual(resubmitted.status_code, status.HTTP_200_OK, resubmitted.data)
        self.assertEqual(ApprovalRequest.objects.filter(object_id=expense_id).count(), 2)
        first_request.refresh_from_db()
        self.assertEqual(first_request.status, ApprovalRequest.Status.RETURNED)
