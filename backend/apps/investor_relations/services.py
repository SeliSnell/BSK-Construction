from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone
from decimal import Decimal, ROUND_HALF_UP
from rest_framework.exceptions import ValidationError

from apps.accounts.models import RoleAssignment
from apps.audit.models import AuditAction
from apps.audit.services import record_audit_event
from apps.projects.models import Task

from .models import (
    InvestorAudienceGroup,
    InvestorDocumentDisclosure,
    InvestorRelationship,
    InvestorRelationshipGrant,
    InvestorMilestoneDisclosure,
    InvestorUpdate,
    InvestorUpdateNotification,
)


def _update_scope_contains_relationship(update, relationship):
    if relationship.organization_id != update.organization_id:
        return False
    if update.project_id:
        return (
            relationship.scope == InvestorRelationship.Scope.PROJECT
            and relationship.project_id == update.project_id
        ) or (
            relationship.scope == InvestorRelationship.Scope.DEVELOPMENT
            and relationship.development_id == update.development_id
        )
    if update.development_id:
        if (
            relationship.scope == InvestorRelationship.Scope.DEVELOPMENT
            and relationship.development_id == update.development_id
        ):
            return True
        return (
            relationship.scope == InvestorRelationship.Scope.PROJECT
            and relationship.project.development_phase.development_id
            == update.development_id
        )
    return False


def _document_scope_contains_relationship(document, relationship):
    if relationship.organization_id != document.project.organization_id:
        return False
    development_id = document.project.development_phase.development_id
    return (
        relationship.scope == InvestorRelationship.Scope.PROJECT
        and relationship.project_id == document.project_id
    ) or (
        relationship.scope == InvestorRelationship.Scope.DEVELOPMENT
        and relationship.development_id == development_id
    )


def resolve_document_audience(disclosure, on_date=None):
    today = on_date or timezone.localdate()
    relationships = {
        relationship.pk: relationship
        for relationship in disclosure.audience_relationships.select_related(
            "account_user",
            "project__development_phase__development",
        )
    }
    for group in disclosure.audience_groups.prefetch_related(
        "relationships__account_user",
        "relationships__project__development_phase__development",
    ):
        if group.organization_id != disclosure.document_version.document.project.organization_id:
            raise ValidationError(
                {"audience_groups": "Audience groups must belong to the document organization."}
            )
        for relationship in group.relationships.all():
            relationships[relationship.pk] = relationship

    if not relationships:
        raise ValidationError(
            {"audience": "Select at least one investor relationship or audience group."}
        )

    grants = InvestorRelationshipGrant.objects.filter(
        relationship_id__in=relationships,
        content_category=InvestorRelationshipGrant.ContentCategory.DOCUMENTS,
        status=InvestorRelationshipGrant.Status.ACTIVE,
        effective_from__lte=today,
    ).filter(
        Q(effective_until__isnull=True) | Q(effective_until__gte=today)
    ).values_list("relationship_id", flat=True)
    authorized_relationship_ids = set(grants)

    errors = []
    for relationship in relationships.values():
        if not _document_scope_contains_relationship(disclosure.document_version.document, relationship):
            errors.append(f"{relationship.name} is outside the document project scope.")
        elif not relationship.is_active_now(today):
            errors.append(f"{relationship.name} is not active on the publication date.")
        elif RoleAssignment.objects.filter(
            user=relationship.account_user,
            organization__is_active=True,
            role__is_active=True,
        ).exists():
            errors.append(f"{relationship.name} belongs to an internal-role account.")
        elif relationship.pk not in authorized_relationship_ids:
            errors.append(f"{relationship.name} lacks an active documents grant.")

    if errors:
        raise ValidationError({"audience": errors})
    return list(relationships.values())


def investor_document_disclosure_is_current(disclosure):
    version = disclosure.document_version
    document = version.document
    return (
        disclosure.status == InvestorDocumentDisclosure.Status.PUBLISHED
        and document.project.is_active
        and document.category.is_active
        and version.version_number == document.latest_version
        and disclosure.approved_title == document.title
        and disclosure.approved_description == document.description
        and disclosure.approved_category_name == document.category.name
    )


def investor_document_version_ids(user, document=None):
    from .access import active_grants_for_user, active_relationships_for_user

    relationship_ids = active_grants_for_user(
        user,
        category=InvestorRelationshipGrant.ContentCategory.DOCUMENTS,
    ).values_list("relationship_id", flat=True)
    relationships = {
        relationship.pk: relationship
        for relationship in active_relationships_for_user(user).filter(
            pk__in=relationship_ids,
        ).select_related("project__development_phase__development", "development")
    }
    if not relationships:
        return set()

    disclosures = InvestorDocumentDisclosure.objects.filter(
        status=InvestorDocumentDisclosure.Status.PUBLISHED,
        published_recipients__in=relationships,
    ).select_related(
        "document_version__document__project__development_phase__development",
        "document_version__document__category",
    ).prefetch_related("published_recipients").distinct()
    if document is not None:
        disclosures = disclosures.filter(document_version__document=document)

    version_ids = set()
    for disclosure in disclosures:
        if not investor_document_disclosure_is_current(disclosure):
            continue
        published_relationship_ids = set(
            relationship.pk
            for relationship in disclosure.published_recipients.all()
        )
        if any(
            _document_scope_contains_relationship(
                disclosure.document_version.document,
                relationship,
            )
            for relationship in relationships.values()
            if relationship.pk in published_relationship_ids
        ):
            version_ids.add(disclosure.document_version_id)
    return version_ids


def investor_document_ids(user):
    from apps.documents.models import DocumentVersion

    version_ids = investor_document_version_ids(user)
    return set(
        DocumentVersion.objects.filter(pk__in=version_ids)
        .values_list("document_id", flat=True)
    )


def resolve_update_audience(update, on_date=None):
    today = on_date or timezone.localdate()
    grant_category = (
        InvestorRelationshipGrant.ContentCategory.ANNOUNCEMENTS
        if update.content_type == InvestorUpdate.ContentType.ANNOUNCEMENT
        else InvestorRelationshipGrant.ContentCategory.APPROVED_UPDATES
    )
    relationships = {
        relationship.pk: relationship
        for relationship in update.audience_relationships.select_related(
            "account_user",
            "project__development_phase__development",
        )
    }
    for group in update.audience_groups.prefetch_related(
        "relationships__account_user",
        "relationships__project__development_phase__development",
    ):
        if group.organization_id != update.organization_id:
            raise ValidationError(
                {"audience_groups": "Audience groups must belong to the update organization."}
            )
        for relationship in group.relationships.all():
            relationships[relationship.pk] = relationship

    if not relationships:
        raise ValidationError(
            {"audience": "Select at least one relationship or named audience group."}
        )

    grants = InvestorRelationshipGrant.objects.filter(
        relationship_id__in=relationships,
        content_category=grant_category,
        status=InvestorRelationshipGrant.Status.ACTIVE,
        effective_from__lte=today,
    ).filter(
        Q(effective_until__isnull=True) | Q(effective_until__gte=today)
    ).values_list("relationship_id", flat=True)
    authorized_relationship_ids = set(grants)

    errors = []
    for relationship in relationships.values():
        if not _update_scope_contains_relationship(update, relationship):
            errors.append(f"{relationship.name} is outside the update scope.")
        elif not relationship.is_active_now(today):
            errors.append(f"{relationship.name} is not active on the publication date.")
        elif RoleAssignment.objects.filter(
            user=relationship.account_user,
            organization__is_active=True,
            role__is_active=True,
        ).exists():
            errors.append(f"{relationship.name} belongs to an internal-role account.")
        elif relationship.pk not in authorized_relationship_ids:
            grant_name = (
                "announcement"
                if update.content_type == InvestorUpdate.ContentType.ANNOUNCEMENT
                else "approved-updates"
            )
            errors.append(
                f"{relationship.name} lacks an active {grant_name} grant."
            )

    if errors:
        raise ValidationError({"audience": errors})
    return list(relationships.values())


@transaction.atomic
def approve_document_disclosure(disclosure, actor):
    disclosure = InvestorDocumentDisclosure.objects.select_for_update().select_related(
        "document_version__document__project__development_phase__development",
        "document_version__document__category",
    ).get(pk=disclosure.pk)
    if disclosure.created_by_id == actor.pk:
        raise ValidationError(
            {"approval": "The requester cannot approve their own document disclosure."}
        )
    if disclosure.status not in {
        InvestorDocumentDisclosure.Status.DRAFT,
        InvestorDocumentDisclosure.Status.WITHDRAWN,
    }:
        raise ValidationError({"status": "This document disclosure is not awaiting approval."})

    version = disclosure.document_version
    document = version.document
    if not document.project.is_active or not document.category.is_active:
        raise ValidationError(
            {"document_version": "The document project and category must be active."}
        )
    if version.version_number != document.latest_version:
        raise ValidationError(
            {"document_version": "Only the latest document version can be published."}
        )
    recipients = resolve_document_audience(disclosure)

    disclosure.status = InvestorDocumentDisclosure.Status.PUBLISHED
    disclosure.approved_by = actor
    disclosure.approved_at = timezone.now()
    disclosure.approved_title = document.title
    disclosure.approved_description = document.description
    disclosure.approved_category_name = document.category.name
    disclosure.withdrawn_by = None
    disclosure.withdrawn_at = None
    disclosure.withdrawal_reason = ""
    disclosure.save(
        update_fields=(
            "status",
            "approved_by",
            "approved_at",
            "approved_title",
            "approved_description",
            "approved_category_name",
            "withdrawn_by",
            "withdrawn_at",
            "withdrawal_reason",
            "updated_at",
        )
    )
    disclosure.published_recipients.set(recipients)
    for relationship in recipients:
        InvestorUpdateNotification.objects.get_or_create(
            recipient=relationship.account_user,
            relationship=relationship,
            document_disclosure=disclosure,
            notification_type=InvestorUpdateNotification.Type.DOCUMENT_PUBLISHED,
            defaults={
                "title": "A document is available",
                "message": f"{document.title} has been approved for your relationship.",
            },
        )
    record_audit_event(
        actor=actor,
        action=AuditAction.APPROVAL,
        entity=disclosure,
        summary="Approved a project document version for investor disclosure.",
        organization_id=document.project.organization_id,
        project_id=document.project_id,
        metadata={
            "document_id": str(document.pk),
            "document_version_id": str(version.pk),
            "recipient_relationship_ids": sorted(str(item.pk) for item in recipients),
        },
    )
    return disclosure


@transaction.atomic
def withdraw_document_disclosure(disclosure, actor, reason):
    disclosure = InvestorDocumentDisclosure.objects.select_for_update().select_related(
        "document_version__document__project",
    ).get(pk=disclosure.pk)
    if disclosure.status != InvestorDocumentDisclosure.Status.PUBLISHED:
        raise ValidationError(
            {"status": "Only published document disclosures can be withdrawn."}
        )
    if not reason.strip():
        raise ValidationError({"reason": "A withdrawal reason is required."})

    disclosure.status = InvestorDocumentDisclosure.Status.WITHDRAWN
    disclosure.withdrawn_by = actor
    disclosure.withdrawn_at = timezone.now()
    disclosure.withdrawal_reason = reason.strip()
    disclosure.save(
        update_fields=(
            "status",
            "withdrawn_by",
            "withdrawn_at",
            "withdrawal_reason",
            "updated_at",
        )
    )
    document = disclosure.document_version.document
    for relationship in disclosure.published_recipients.select_related("account_user"):
        InvestorUpdateNotification.objects.get_or_create(
            recipient=relationship.account_user,
            relationship=relationship,
            document_disclosure=disclosure,
            notification_type=InvestorUpdateNotification.Type.DOCUMENT_WITHDRAWN,
            defaults={
                "title": "Document access withdrawn",
                "message": (
                    f"Access to {disclosure.approved_title or document.title} was withdrawn. "
                    f"Reason: {disclosure.withdrawal_reason}"
                )[:500],
            },
        )
    record_audit_event(
        actor=actor,
        action=AuditAction.STATUS_CHANGE,
        entity=disclosure,
        summary="Withdrew a published project document from investor disclosure.",
        organization_id=document.project.organization_id,
        project_id=document.project_id,
        metadata={
            "document_id": str(document.pk),
            "document_version_id": str(disclosure.document_version_id),
            "reason": disclosure.withdrawal_reason,
        },
    )
    return disclosure


def _record_update_event(actor, update, action, summary, metadata=None):
    record_audit_event(
        actor=actor,
        action=action,
        entity=update,
        summary=summary,
        organization_id=update.organization_id,
        project_id=update.project_id,
        metadata={
            "revision_number": update.revision_number,
            **(metadata or {}),
        },
    )


def milestone_has_approved_evidence(milestone):
    if (
        not milestone.is_active
        or milestone.status != "achieved"
        or milestone.achieved_date is None
        or milestone.work_package_id is None
    ):
        return False

    from apps.site_operations.models import SiteReportActivity

    return SiteReportActivity.objects.filter(
        report__project_id=milestone.project_id,
        report__status="approved",
        report__reviewed_by__isnull=False,
        report__reviewed_at__isnull=False,
        report__report_date__lte=milestone.achieved_date,
    ).filter(
        Q(work_package_id=milestone.work_package_id)
        | Q(task__work_package_id=milestone.work_package_id)
    ).exists()


def milestone_disclosure_is_current(disclosure):
    milestone = disclosure.milestone
    return (
        disclosure.status == InvestorMilestoneDisclosure.Status.PUBLISHED
        and milestone.is_active
        and milestone.status == "achieved"
        and milestone.achieved_date is not None
        and milestone_has_approved_evidence(milestone)
        and disclosure.approved_name == milestone.name
        and disclosure.approved_target_date == milestone.target_date
        and disclosure.approved_achieved_date == milestone.achieved_date
        and disclosure.approved_work_package_id == milestone.work_package_id
    )


def verified_progress_for_project(project):
    from apps.site_operations.models import SiteReportActivity

    tasks_by_measure = {}
    tasks = list(Task.objects.filter(
        project=project,
        is_active=True,
        work_package__isnull=False,
        work_package__is_active=True,
        planned_quantity__isnull=False,
    ).exclude(planned_unit="").select_related("work_package"))
    for task in tasks:
        key = (task.work_package_id, task.planned_unit)
        tasks_by_measure.setdefault(key, []).append(task)

    reviewed_quantities = {
        (row["task_id"], row["unit"]): row["total"]
        for row in SiteReportActivity.objects.filter(
            task_id__in=[task.pk for task in tasks],
            report__project=project,
            report__status="approved",
            report__reviewed_by__isnull=False,
            report__reviewed_at__isnull=False,
            quantity__isnull=False,
        ).values("task_id", "unit").annotate(total=Sum("quantity"))
    }

    progress = []
    for (work_package_id, unit), measure_tasks in tasks_by_measure.items():
        planned_quantity = sum(
            (task.planned_quantity for task in measure_tasks),
            Decimal("0"),
        )
        reviewed_quantity = Decimal("0")
        complete_evidence = True
        for task in measure_tasks:
            total = reviewed_quantities.get((task.pk, unit))
            if total is None:
                complete_evidence = False
                break
            reviewed_quantity += total

        if not complete_evidence or planned_quantity <= 0:
            continue

        percentage = (
            reviewed_quantity / planned_quantity * 100
        ).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        work_package = measure_tasks[0].work_package
        progress.append({
            "work_package_id": str(work_package_id),
            "work_package": work_package.name,
            "unit": unit,
            "planned_quantity": format(planned_quantity.normalize(), "f"),
            "reviewed_quantity": format(reviewed_quantity.normalize(), "f"),
            "reviewed_progress_percent": min(100, int(percentage)),
        })

    return sorted(progress, key=lambda row: (row["work_package"], row["unit"]))


@transaction.atomic
def approve_milestone_disclosure(disclosure, actor):
    disclosure = InvestorMilestoneDisclosure.objects.select_for_update().select_related(
        "milestone__project__development_phase__development",
        "milestone__work_package",
    ).get(pk=disclosure.pk)
    if disclosure.created_by_id == actor.pk:
        raise ValidationError(
            {"approval": "The requester cannot approve their own milestone disclosure."}
        )
    if disclosure.status not in {
        InvestorMilestoneDisclosure.Status.DRAFT,
        InvestorMilestoneDisclosure.Status.WITHDRAWN,
    } and (
        disclosure.status != InvestorMilestoneDisclosure.Status.PUBLISHED
        or milestone_disclosure_is_current(disclosure)
    ):
        raise ValidationError(
            {"status": "This disclosure is not awaiting approval or re-approval."}
        )
    milestone = disclosure.milestone
    if not milestone_has_approved_evidence(milestone):
        raise ValidationError(
            {
                "milestone": (
                    "The milestone must be achieved, dated, linked to a work package, "
                    "and supported by a PM-approved site report on or before its achieved date."
                )
            }
        )

    disclosure.status = InvestorMilestoneDisclosure.Status.PUBLISHED
    disclosure.approved_by = actor
    disclosure.approved_at = timezone.now()
    disclosure.approved_name = milestone.name
    disclosure.approved_target_date = milestone.target_date
    disclosure.approved_achieved_date = milestone.achieved_date
    disclosure.approved_work_package_id = milestone.work_package_id
    disclosure.withdrawn_by = None
    disclosure.withdrawn_at = None
    disclosure.withdrawal_reason = ""
    disclosure.save(
        update_fields=(
            "status",
            "approved_by",
            "approved_at",
            "approved_name",
            "approved_target_date",
            "approved_achieved_date",
            "approved_work_package_id",
            "withdrawn_by",
            "withdrawn_at",
            "withdrawal_reason",
            "updated_at",
        )
    )
    record_audit_event(
        actor=actor,
        action=AuditAction.APPROVAL,
        entity=disclosure,
        summary="Approved a project milestone for investor disclosure.",
        organization_id=milestone.project.organization_id,
        project_id=milestone.project_id,
        metadata={
            "milestone_id": str(milestone.pk),
            "work_package_id": str(milestone.work_package_id),
            "evidence_cutoff_date": milestone.achieved_date.isoformat(),
        },
    )
    return disclosure


@transaction.atomic
def withdraw_milestone_disclosure(disclosure, actor, reason):
    disclosure = InvestorMilestoneDisclosure.objects.select_for_update().select_related(
        "milestone__project",
    ).get(pk=disclosure.pk)
    if disclosure.status != InvestorMilestoneDisclosure.Status.PUBLISHED:
        raise ValidationError(
            {"status": "Only published milestone disclosures can be withdrawn."}
        )
    if not reason.strip():
        raise ValidationError({"reason": "A withdrawal reason is required."})

    disclosure.status = InvestorMilestoneDisclosure.Status.WITHDRAWN
    disclosure.withdrawn_by = actor
    disclosure.withdrawn_at = timezone.now()
    disclosure.withdrawal_reason = reason.strip()
    disclosure.save(
        update_fields=(
            "status",
            "withdrawn_by",
            "withdrawn_at",
            "withdrawal_reason",
            "updated_at",
        )
    )
    record_audit_event(
        actor=actor,
        action=AuditAction.STATUS_CHANGE,
        entity=disclosure,
        summary="Withdrew a published project milestone from investor disclosure.",
        organization_id=disclosure.milestone.project.organization_id,
        project_id=disclosure.milestone.project_id,
        metadata={
            "milestone_id": str(disclosure.milestone_id),
            "reason": disclosure.withdrawal_reason,
        },
    )
    return disclosure


@transaction.atomic
def publish_update(update, actor):
    update = InvestorUpdate.objects.select_for_update().get(pk=update.pk)
    if update.status != InvestorUpdate.Status.APPROVED:
        raise ValidationError(
            {"status": "Only approved updates can be published."}
        )

    recipients = resolve_update_audience(update)
    previous_revision = update.previous_revision
    correction = bool(previous_revision and previous_revision.published_at)

    if previous_revision and previous_revision.status == InvestorUpdate.Status.PUBLISHED:
        previous_revision.status = InvestorUpdate.Status.SUPERSEDED
        previous_revision.save(update_fields=("status", "updated_at"))
        _record_update_event(
            actor,
            previous_revision,
            AuditAction.STATUS_CHANGE,
            "Investor update superseded by a corrected revision.",
            {"superseded_by": str(update.pk)},
        )

    update.published_recipients.set(recipients)
    update.status = InvestorUpdate.Status.PUBLISHED
    update.published_by = actor
    update.published_at = timezone.now()
    update.save(
        update_fields=("status", "published_by", "published_at", "updated_at")
    )

    notification_type = (
        InvestorUpdateNotification.Type.CORRECTED
        if correction
        else InvestorUpdateNotification.Type.PUBLISHED
    )
    notified_relationships = {relationship.pk: relationship for relationship in recipients}
    if correction and previous_revision:
        for relationship in previous_revision.published_recipients.select_related(
            "account_user"
        ):
            notified_relationships[relationship.pk] = relationship
    for relationship in notified_relationships.values():
        InvestorUpdateNotification.objects.get_or_create(
            recipient=relationship.account_user,
            relationship=relationship,
            update=update,
            notification_type=notification_type,
            defaults={
                "title": update.title,
                "message": (
                    (
                        "A corrected announcement is available."
                        if update.content_type == InvestorUpdate.ContentType.ANNOUNCEMENT
                        else "A corrected investor update is available."
                    )
                    if correction
                    else (
                        "A new announcement is available."
                        if update.content_type == InvestorUpdate.ContentType.ANNOUNCEMENT
                        else "A new investor update is available."
                    )
                ),
            },
        )

    _record_update_event(
        actor,
        update,
        AuditAction.APPROVAL,
        "Investor update published.",
        {
            "recipient_relationship_ids": [
                str(relationship.pk) for relationship in recipients
            ],
        },
    )
    return update


@transaction.atomic
def withdraw_update(update, actor, reason):
    update = InvestorUpdate.objects.select_for_update().get(pk=update.pk)
    if update.status != InvestorUpdate.Status.PUBLISHED:
        raise ValidationError(
            {"status": "Only currently published updates can be withdrawn."}
        )
    if not reason.strip():
        raise ValidationError({"reason": "A withdrawal reason is required."})

    today = timezone.localdate()
    grant_category = (
        InvestorRelationshipGrant.ContentCategory.ANNOUNCEMENTS
        if update.content_type == InvestorUpdate.ContentType.ANNOUNCEMENT
        else InvestorRelationshipGrant.ContentCategory.APPROVED_UPDATES
    )
    grants = InvestorRelationshipGrant.objects.filter(
        content_category=grant_category,
        status=InvestorRelationshipGrant.Status.ACTIVE,
        effective_from__lte=today,
    ).filter(
        Q(effective_until__isnull=True) | Q(effective_until__gte=today)
    )
    relationships = list(
        update.published_recipients.select_related("account_user").filter(
            status=InvestorRelationship.Status.ACTIVE,
            effective_from__lte=today,
        ).filter(
            Q(effective_until__isnull=True) | Q(effective_until__gte=today)
        ).filter(
            grants__in=grants
        ).distinct()
    )
    relationships = [
        relationship
        for relationship in relationships
        if not RoleAssignment.objects.filter(
            user=relationship.account_user,
            organization__is_active=True,
            role__is_active=True,
        ).exists()
    ]

    update.status = InvestorUpdate.Status.WITHDRAWN
    update.withdrawn_by = actor
    update.withdrawn_at = timezone.now()
    update.withdrawal_reason = reason.strip()
    update.save(
        update_fields=(
            "status",
            "withdrawn_by",
            "withdrawn_at",
            "withdrawal_reason",
            "updated_at",
        )
    )
    for relationship in relationships:
        InvestorUpdateNotification.objects.get_or_create(
            recipient=relationship.account_user,
            relationship=relationship,
            update=update,
            notification_type=InvestorUpdateNotification.Type.WITHDRAWN,
            defaults={
                "title": update.title,
                "message": (
                    "An investor announcement has been withdrawn."
                    if update.content_type == InvestorUpdate.ContentType.ANNOUNCEMENT
                    else "An investor update has been withdrawn."
                ),
            },
        )
    _record_update_event(
        actor,
        update,
        AuditAction.STATUS_CHANGE,
        "Investor update withdrawn.",
        {"reason": update.withdrawal_reason},
    )
    return update
