from django.db.models import Q
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import BasePermission

from apps.accounts.models import RoleAssignment
from apps.audit.models import AuditAction
from apps.audit.services import record_model_change
from apps.projects.models import Project, ProjectContractor
from config.api.responses import api_response

from .models import Contract, ContractorProgressSubmission
from .serializers import ContractSerializer, ContractorProgressSubmissionSerializer


def _get_project_for_contract(contract_pk=None, assignment_data=None):
    """Resolve the Project for a contract permission check."""
    if contract_pk:
        contract = Contract.objects.filter(pk=contract_pk).select_related(
            "assignment__project"
        ).first()
        if contract is not None:
            return contract.assignment.project
    if assignment_data:
        assignment = ProjectContractor.objects.filter(
            pk=assignment_data
        ).select_related("project").first()
        if assignment is not None:
            return assignment.project
    return None


def _get_project_for_submission(submission_pk=None, contract_data=None):
    """Resolve the Project for a submission permission check."""
    if submission_pk:
        submission = ContractorProgressSubmission.objects.filter(
            pk=submission_pk
        ).select_related("contract__assignment__project").first()
        if submission is not None:
            return submission.contract.assignment.project
    if contract_data:
        contract = Contract.objects.filter(
            pk=contract_data
        ).select_related("assignment__project").first()
        if contract is not None:
            return contract.assignment.project
    return None


class ContractPermission(BasePermission):
    message = "You do not have permission to access contract records."

    def has_permission(self, request, view) -> bool:
        if not getattr(request.user, "is_authenticated", False):
            return False
        if getattr(request.user, "is_superuser", False):
            return True

        action = getattr(view, "action", None)
        permission_codes = (
            ("contracts-view", "contractors-view", "contractors-manage", "finance-view", "finance-manage")
            if action in {"list", "retrieve"}
            else ("contractors-manage",)
        )

        if action == "list":
            # Allow any user with the permission; queryset scopes the results.
            return RoleAssignment.objects.filter(
                user=request.user,
                organization__is_active=True,
                role__is_active=True,
                role__permissions__code__in=permission_codes,
            ).exists()

        project = _get_project_for_contract(
            contract_pk=view.kwargs.get("pk"),
            assignment_data=request.data.get("assignment"),
        )
        if project is None:
            return False

        return RoleAssignment.objects.filter(
            user=request.user,
            organization=project.organization,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=permission_codes,
        ).filter(
            Q(project_id__isnull=True) | Q(project_id=project.pk)
        ).exists()


class ContractViewSet(viewsets.ModelViewSet):
    serializer_class = ContractSerializer
    permission_classes = (ContractPermission,)

    def get_queryset(self):
        queryset = Contract.objects.select_related(
            "assignment__project__organization",
            "assignment__contractor",
        )

        assignment_id = self.request.query_params.get("assignment")
        if assignment_id:
            queryset = queryset.filter(assignment_id=assignment_id)

        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(assignment__project_id=project_id)

        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        contract_type = self.request.query_params.get("contract_type")
        if contract_type:
            queryset = queryset.filter(contract_type=contract_type)

        if getattr(self.request.user, "is_superuser", False):
            return queryset

        assignments = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=("contracts-view", "contractors-view", "contractors-manage", "finance-view", "finance-manage"),
        )
        organization_ids = assignments.filter(
            project_id__isnull=True
        ).values("organization_id")
        project_ids = assignments.filter(
            project_id__isnull=False
        ).values("project_id")
        return queryset.filter(
            Q(assignment__project__organization_id__in=organization_ids)
            | Q(assignment__project_id__in=project_ids)
        ).distinct()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        contract = serializer.save()
        record_model_change(
            actor=request.user,
            entity=contract,
            action=AuditAction.CREATE,
            organization_id=contract.assignment.project.organization_id,
            project_id=contract.assignment.project_id,
        )
        return api_response(
            serializer.data,
            message="Contract created.",
            status_code=status.HTTP_201_CREATED,
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return api_response(serializer.data, message="Contract record.")

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return api_response(serializer.data, message="Contract updated.")

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        self.perform_destroy(instance)
        return api_response(None, message="Contract deleted.", status_code=status.HTTP_204_NO_CONTENT)

    def perform_update(self, serializer):
        contract = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=contract,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=contract.assignment.project.organization_id,
            project_id=contract.assignment.project_id,
        )

    def perform_destroy(self, instance):
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
            organization_id=instance.assignment.project.organization_id,
            project_id=instance.assignment.project_id,
        )
        instance.delete()


class SubmissionPermission(BasePermission):
    message = "You do not have permission to access contractor progress submissions."

    def has_permission(self, request, view) -> bool:
        if not getattr(request.user, "is_authenticated", False):
            return False
        if getattr(request.user, "is_superuser", False):
            return True

        action = getattr(view, "action", None)

        if action == "list":
            return RoleAssignment.objects.filter(
                user=request.user,
                organization__is_active=True,
                role__is_active=True,
                role__permissions__code__in=(
                    "contracts-view",
                    "contractors-view",
                    "contractors-manage",
                    "contractor-progress-submit",
                ),
            ).exists()

        project = _get_project_for_submission(
            submission_pk=view.kwargs.get("pk"),
            contract_data=request.data.get("contract"),
        )
        if project is None:
            return False

        project_assignments = RoleAssignment.objects.filter(
            user=request.user,
            organization=project.organization,
            organization__is_active=True,
            role__is_active=True,
        ).filter(
            Q(project_id__isnull=True) | Q(project_id=project.pk)
        )

        if action == "review":
            return project_assignments.filter(
                role__permissions__code="contractors-manage",
            ).exists()

        if action in {"create", "update", "partial_update", "destroy", "submit"}:
            if project_assignments.filter(
                role__permissions__code="contractors-manage",
            ).exists():
                return True
            if not project_assignments.filter(
                role__permissions__code="contractor-progress-submit",
            ).exists():
                return False
            if action == "create":
                return True

            submission = ContractorProgressSubmission.objects.filter(
                pk=view.kwargs.get("pk"),
            ).first()
            if submission is None or submission.created_by_id != request.user.pk:
                return False
            if action in {"update", "partial_update", "destroy"}:
                return submission.status in {
                    ContractorProgressSubmission.Status.DRAFT,
                    ContractorProgressSubmission.Status.RETURNED,
                }
            return submission.status in {
                ContractorProgressSubmission.Status.DRAFT,
                ContractorProgressSubmission.Status.RETURNED,
            }

        return project_assignments.filter(
            role__permissions__code__in=(
                "contracts-view",
                "contractors-view",
                "contractors-manage",
                "contractor-progress-submit",
            ),
        ).exists()


class ContractorProgressSubmissionViewSet(viewsets.ModelViewSet):
    serializer_class = ContractorProgressSubmissionSerializer
    permission_classes = (SubmissionPermission,)

    def get_queryset(self):
        queryset = ContractorProgressSubmission.objects.select_related(
            "contract__assignment__project__organization",
            "contract__assignment__contractor",
            "submitted_by",
            "reviewed_by",
        )

        contract_id = self.request.query_params.get("contract")
        if contract_id:
            queryset = queryset.filter(contract_id=contract_id)

        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(contract__assignment__project_id=project_id)

        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        if getattr(self.request.user, "is_superuser", False):
            return queryset

        role_assignments = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=(
                "contracts-view",
                "contractors-view",
                "contractors-manage",
                "contractor-progress-submit",
            ),
        )
        organization_ids = role_assignments.filter(
            project_id__isnull=True
        ).values("organization_id")
        project_ids = role_assignments.filter(
            project_id__isnull=False
        ).values("project_id")
        return queryset.filter(
            Q(contract__assignment__project__organization_id__in=organization_ids)
            | Q(contract__assignment__project_id__in=project_ids)
        ).distinct()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        submission = serializer.save(created_by=request.user)
        record_model_change(
            actor=request.user,
            entity=submission,
            action=AuditAction.CREATE,
            organization_id=submission.contract.assignment.project.organization_id,
            project_id=submission.contract.assignment.project_id,
        )
        return api_response(
            serializer.data,
            message="Progress submission created.",
            status_code=status.HTTP_201_CREATED,
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return api_response(serializer.data, message="Progress submission record.")

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        if instance.status not in {
            ContractorProgressSubmission.Status.DRAFT,
            ContractorProgressSubmission.Status.RETURNED,
        }:
            return api_response(
                None,
                message="Only draft or returned submissions can be edited.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return api_response(serializer.data, message="Progress submission updated.")

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.status not in {
            ContractorProgressSubmission.Status.DRAFT,
            ContractorProgressSubmission.Status.RETURNED,
        }:
            return api_response(
                None,
                message="Only draft or returned submissions can be deleted.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        self.perform_destroy(instance)
        return api_response(None, message="Progress submission deleted.", status_code=status.HTTP_204_NO_CONTENT)

    def perform_update(self, serializer):
        submission = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=submission,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=submission.contract.assignment.project.organization_id,
            project_id=submission.contract.assignment.project_id,
        )

    def perform_destroy(self, instance):
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
            organization_id=instance.contract.assignment.project.organization_id,
            project_id=instance.contract.assignment.project_id,
        )
        instance.delete()

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        submission = self.get_object()
        if submission.status not in {
            ContractorProgressSubmission.Status.DRAFT,
            ContractorProgressSubmission.Status.RETURNED,
        }:
            return api_response(
                None,
                message="Only draft or returned submissions can be submitted.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        submission.status = ContractorProgressSubmission.Status.SUBMITTED
        submission.submitted_by = request.user
        submission.submitted_at = timezone.now()
        submission.reviewed_by = None
        submission.reviewed_at = None
        submission.save(
            update_fields=(
                "status",
                "submitted_by",
                "submitted_at",
                "reviewed_by",
                "reviewed_at",
                "updated_at",
            )
        )
        record_model_change(
            actor=request.user,
            entity=submission,
            action=AuditAction.STATUS_CHANGE,
            changed_fields=["status"],
            organization_id=submission.contract.assignment.project.organization_id,
            project_id=submission.contract.assignment.project_id,
        )
        return api_response(
            ContractorProgressSubmissionSerializer(submission).data,
            message="Progress submission submitted.",
        )

    @action(detail=True, methods=["post"])
    def review(self, request, pk=None):
        submission = self.get_object()
        decision = request.data.get("decision")
        if decision not in {"approved", "returned"}:
            return api_response(
                None,
                message="Decision must be 'approved' or 'returned'.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if submission.status != ContractorProgressSubmission.Status.SUBMITTED:
            return api_response(
                None,
                message="Only submitted progress submissions can be reviewed.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        reviewer_comment = str(request.data.get("reviewer_comment", "")).strip()
        if decision == "returned" and not reviewer_comment:
            return api_response(
                None,
                message="A reviewer comment is required when returning a progress submission.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        submission.status = (
            ContractorProgressSubmission.Status.APPROVED
            if decision == "approved"
            else ContractorProgressSubmission.Status.RETURNED
        )
        submission.reviewed_by = request.user
        submission.reviewed_at = timezone.now()
        if reviewer_comment:
            submission.reviewer_comment = reviewer_comment
            submission.save(
                update_fields=(
                    "status",
                    "reviewed_by",
                    "reviewed_at",
                    "reviewer_comment",
                    "updated_at",
                )
            )
        else:
            submission.save(
                update_fields=(
                    "status",
                    "reviewed_by",
                    "reviewed_at",
                    "updated_at",
                )
            )
        record_model_change(
            actor=request.user,
            entity=submission,
            action=AuditAction.STATUS_CHANGE,
            changed_fields=["status", "reviewed_by", "reviewed_at"],
            organization_id=submission.contract.assignment.project.organization_id,
            project_id=submission.contract.assignment.project_id,
        )
        return api_response(
            ContractorProgressSubmissionSerializer(submission).data,
            message=f"Progress submission {decision}.",
        )
