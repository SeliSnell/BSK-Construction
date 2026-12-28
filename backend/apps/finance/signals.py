from decimal import Decimal

from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.organizations.models import Organization

from .models import ApprovalDefinition


DEFAULT_ROUTES = (
    ("budget", "Project budget", "budgets-approve"),
    ("budget_revision", "Budget revision", "budgets-approve"),
    ("expense", "Expense", "payments-approve"),
    ("payment_request", "Payment request", "payments-approve"),
)


@receiver(post_save, sender=Organization)
def create_default_finance_approval_routes(sender, instance, created, **kwargs):
    if not created:
        return
    for record_type, label, permission in DEFAULT_ROUTES:
        ApprovalDefinition.objects.update_or_create(
            organization=instance,
            record_type=record_type,
            name=f"Default {label} approval",
            defaults={
                "minimum_amount": Decimal("0"),
                "maximum_amount": None,
                "approver_permission": permission,
                "approval_level": 1,
                "is_active": True,
            },
        )
