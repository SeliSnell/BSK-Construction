from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import AccessPermission, Role, RoleAssignment
from apps.audit.models import AuditLog
from apps.contractors.models import Contract
from apps.finance.models import (ApprovalDefinition, BudgetCategory, BudgetRevision,
                                 ContractorPayment, Expense, PaymentRequest, ProjectBudget)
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
