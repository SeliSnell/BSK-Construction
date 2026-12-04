from collections.abc import Mapping
from typing import Any
from uuid import UUID

from django.db import models

from .models import AuditAction, AuditLog


def record_audit_event(
    *,
    actor: Any,
    action: str,
    entity: models.Model,
    summary: str,
    organization_id: UUID | None = None,
    project_id: UUID | None = None,
    metadata: Mapping[str, Any] | None = None,
) -> AuditLog:
    """Record a saved entity event without sensitive field values."""
    if action not in AuditAction.values:
        raise ValueError(f"Unsupported audit action: {action}")
    if entity.pk is None:
        raise ValueError("Audit events require a saved entity.")
    if not summary.strip():
        raise ValueError("Audit event summaries cannot be blank.")
    if metadata is not None and not isinstance(metadata, Mapping):
        raise TypeError("Audit metadata must be a mapping.")

    if organization_id is None:
        organization_id = getattr(entity, "organization_id", None)
        if organization_id is None and entity._meta.model_name == "organization":
            organization_id = entity.pk
    if project_id is None:
        project_id = getattr(entity, "project_id", None)

    if not getattr(actor, "is_authenticated", False):
        actor = None

    actor_identifier = actor.get_username() if actor is not None else ""
    return AuditLog.objects.create(
        actor=actor,
        actor_identifier=actor_identifier,
        action=action,
        entity_type=entity._meta.label_lower,
        entity_id=str(entity.pk),
        organization_id=organization_id,
        project_id=project_id,
        summary=summary,
        metadata=dict(metadata or {}),
    )


def record_model_change(
    *,
    actor: Any,
    entity: models.Model,
    action: str,
    changed_fields: list[str] | None = None,
    organization_id: UUID | None = None,
    project_id: UUID | None = None,
) -> AuditLog:
    fields = sorted(set(changed_fields or []))
    is_permission_change = (
        action == AuditAction.UPDATE
        and entity._meta.model_name == "role"
        and "permissions" in fields
    )
    if is_permission_change:
        action = AuditAction.PERMISSION_CHANGE
    elif action == AuditAction.UPDATE and "status" in fields:
        action = AuditAction.STATUS_CHANGE

    verb = {
        AuditAction.CREATE: "Created",
        AuditAction.UPDATE: "Updated",
        AuditAction.DELETE: "Deleted",
        AuditAction.PERMISSION_CHANGE: "Changed permissions for",
        AuditAction.STATUS_CHANGE: "Changed status for",
    }.get(action, "Changed")
    summary = f"{verb} {entity._meta.verbose_name}."
    metadata = {"changed_fields": fields} if fields else {}

    return record_audit_event(
        actor=actor,
        action=action,
        entity=entity,
        summary=summary,
        metadata=metadata,
        organization_id=organization_id,
        project_id=project_id,
    )
