from rest_framework.routers import DefaultRouter
from .views import (ApprovalDefinitionViewSet, BudgetCategoryViewSet, BudgetLineViewSet,
                    BudgetRevisionViewSet, ContractorPaymentViewSet, ExpenseViewSet,
                    PaymentRequestViewSet, ProjectBudgetViewSet)

router=DefaultRouter()
router.register("budget-categories",BudgetCategoryViewSet,basename="budget-category")
router.register("budgets",ProjectBudgetViewSet,basename="project-budget")
router.register("budget-lines",BudgetLineViewSet,basename="budget-line")
router.register("budget-revisions",BudgetRevisionViewSet,basename="budget-revision")
router.register("expenses",ExpenseViewSet,basename="expense")
router.register("payment-requests",PaymentRequestViewSet,basename="payment-request")
router.register("contractor-payments",ContractorPaymentViewSet,basename="contractor-payment")
router.register("approval-definitions",ApprovalDefinitionViewSet,basename="approval-definition")
urlpatterns=router.urls
