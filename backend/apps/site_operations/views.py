from decimal import Decimal

from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.db.models.deletion import ProtectedError
from django.db.models.functions import Coalesce
from django.http import FileResponse
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.models import RoleAssignment
from apps.audit.models import AuditAction
from apps.audit.services import record_model_change
from apps.inventory.models import MaterialAllocation
from apps.inventory.services import consume_material_allocation
from apps.projects.models import Project, Site
from config.api.responses import api_response

from .models import (
    AttendanceRecord,
    EquipmentCustody,
    EquipmentUsage,
    MaterialConsumption,
    SiteReport,
    SiteReportActivity,
    SiteReportAttachment,
    SiteObservation,
    WorkforceDeployment,
)
from .serializers import (
    AttendanceRecordSerializer,
    EquipmentCustodyReturnSerializer,
    EquipmentCustodySerializer,
    EquipmentUsageSerializer,
    MaterialConsumptionSerializer,
    SiteReportActivitySerializer,
    SiteReportAttachmentSerializer,
    SiteObservationSerializer,
    SiteReportSerializer,
    WorkforceDeploymentSerializer,
)


class SiteReportPermission(BasePermission):
    message = "You do not have permission to access this site report."

    def has_permission(self, request, view) -> bool:
        if not request.user.is_authenticated:
            return False

        if getattr(view, "action", None) == "review":
            permission_code = "site-reports-review"
        elif getattr(view, "action", None) in {
            "create",
            "update",
            "partial_update",
            "destroy",
            "submit",
        }:
            permission_code = "site-reports-submit"
        else:
            permission_code = None

        project_id = view.kwargs.get("project_pk")
        project = None
        if getattr(view, "basename", None) == "site-report":
            report_id = view.kwargs.get("pk")
            if report_id:
                report = SiteReport.objects.filter(pk=report_id).select_related(
                    "project"
                ).first()
                if report is not None:
                    project = report.project
        elif getattr(view, "basename", None) == "site-report-activity":
            activity_id = view.kwargs.get("pk")
            if activity_id:
                activity = SiteReportActivity.objects.filter(
                    pk=activity_id
                ).select_related("report__project").first()
                if activity is not None:
                    project = activity.report.project
            else:
                report_id = request.data.get("report") or request.query_params.get(
                    "report"
                )
                if report_id:
                    report = SiteReport.objects.filter(
                        pk=report_id
                    ).select_related("project").first()
                    if report is not None:
                        project = report.project
        elif getattr(view, "basename", None) == "site-report-attachment":
            attachment_id = view.kwargs.get("pk")
            if attachment_id:
                attachment = SiteReportAttachment.objects.filter(
                    pk=attachment_id
                ).select_related("report__project").first()
                if attachment is not None:
                    project = attachment.report.project
            else:
                report_id = request.data.get("report") or request.query_params.get(
                    "report"
                )
                if report_id:
                    report = SiteReport.objects.filter(
                        pk=report_id
                    ).select_related("project").first()
                    if report is not None:
                        project = report.project
        if project is None and project_id:
            project = Project.objects.filter(pk=project_id).first()
        if project is None and getattr(view, "action", None) == "create":
            project = Project.objects.filter(
                pk=request.data.get("project")
            ).first()
        if project is None:
            project_id = request.query_params.get("project")
            if project_id:
                project = Project.objects.filter(pk=project_id).first()
        if project is None:
            site_id = request.query_params.get("site")
            if site_id:
                site = Site.objects.filter(pk=site_id).select_related("project").first()
                if site is not None:
                    project = site.project
        if project is None:
            return False

        if getattr(request.user, "is_superuser", False):
            return True
        if permission_code is None:
            return RoleAssignment.objects.filter(
                user=request.user,
                organization=project.organization,
                organization__is_active=True,
                role__is_active=True,
                role__permissions__code__in=(
                    "site-reports-submit",
                    "site-reports-review",
                ),
            ).filter(
                Q(project_id__isnull=True) | Q(project_id=project.pk)
            ).exists()
        return RoleAssignment.objects.filter(
            user=request.user,
            organization=project.organization,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code=permission_code,
        ).filter(
            Q(project_id__isnull=True) | Q(project_id=project.pk)
        ).exists()


class SiteReportViewSet(viewsets.ModelViewSet):
    serializer_class = SiteReportSerializer
    permission_classes = (SiteReportPermission,)

    def get_queryset(self):
        queryset = SiteReport.objects.select_related(
            "project",
            "site",
            "submitted_by",
            "reviewed_by",
        ).prefetch_related(
            "activities",
            "workforce_deployments",
            "attendance_records",
            "equipment_usage_records",
            "material_consumption_records",
            "observations",
        )
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        site_id = self.request.query_params.get("site")
        if site_id:
            queryset = queryset.filter(site_id=site_id)
        report_type = self.request.query_params.get("report_type")
        if report_type:
            queryset = queryset.filter(report_type=report_type)
        report_status = self.request.query_params.get("status")
        if report_status:
            queryset = queryset.filter(status=report_status)
        report_date = self.request.query_params.get("report_date")
        if report_date:
            queryset = queryset.filter(report_date=report_date)
        report_date_after = self.request.query_params.get("report_date_after")
        if report_date_after:
            queryset = queryset.filter(report_date__gte=report_date_after)
        report_date_before = self.request.query_params.get("report_date_before")
        if report_date_before:
            queryset = queryset.filter(report_date__lte=report_date_before)
        if getattr(self.request.user, "is_superuser", False):
            return queryset

        assignments = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
        ).filter(
            role__permissions__code__in=(
                "site-reports-submit",
                "site-reports-review",
            )
        )
        organization_ids = assignments.filter(
            project_id__isnull=True,
        ).values("organization_id")
        project_ids = assignments.filter(
            project_id__isnull=False,
        ).values("project_id")
        return queryset.filter(
            Q(project__organization_id__in=organization_ids)
            | Q(project_id__in=project_ids)
        ).distinct()

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        report = serializer.save(submitted_by=request.user)
        record_model_change(
            actor=request.user,
            entity=report,
            action=AuditAction.CREATE,
            organization_id=report.project.organization_id,
            project_id=report.project_id,
        )
        return api_response(
            serializer.data,
            message="Site report created.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request: Request, *args, **kwargs) -> Response:
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return api_response(serializer.data, message="Site report updated.")

    def partial_update(self, request: Request, *args, **kwargs) -> Response:
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def perform_update(self, serializer):
        report = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=report,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=report.project.organization_id,
            project_id=report.project_id,
        )

    def perform_destroy(self, instance):
        if instance.status != SiteReport.Status.DRAFT:
            raise ValidationError(
                {"status": "Submitted or reviewed reports cannot be deleted."}
            )
        try:
            with transaction.atomic():
                record_model_change(
                    actor=self.request.user,
                    entity=instance,
                    action=AuditAction.DELETE,
                    organization_id=instance.project.organization_id,
                    project_id=instance.project_id,
                )
                instance.delete()
        except ProtectedError as error:
            raise ValidationError(
                {"corrective_actions": "Delete linked corrective actions before deleting this report."}
            ) from error

    @action(detail=True, methods=["post"])
    def submit(self, request: Request, pk=None) -> Response:
        report = self.get_object()
        if report.status not in {
            SiteReport.Status.DRAFT,
            SiteReport.Status.RETURNED,
        }:
            return api_response(
                None,
                message="Only draft or returned reports can be submitted.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        report.status = SiteReport.Status.SUBMITTED
        report.submitted_by = request.user
        report.submitted_at = timezone.now()
        report.reviewed_by = None
        report.reviewed_at = None
        report.save(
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
            entity=report,
            action=AuditAction.STATUS_CHANGE,
            changed_fields=["status"],
            organization_id=report.project.organization_id,
            project_id=report.project_id,
        )
        return api_response(
            SiteReportSerializer(report).data,
            message="Site report submitted.",
        )

    @action(detail=True, methods=["post"])
    def review(self, request: Request, pk=None) -> Response:
        report = self.get_object()
        decision = request.data.get("decision")
        if decision not in {"approved", "returned"}:
            return api_response(
                None,
                message="Decision must be approved or returned.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        if report.status != SiteReport.Status.SUBMITTED:
            return api_response(
                None,
                message="Only submitted reports can be reviewed.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        report.status = (
            SiteReport.Status.APPROVED
            if decision == "approved"
            else SiteReport.Status.RETURNED
        )
        report.reviewed_by = request.user
        report.reviewed_at = timezone.now()
        supervisor_comment = request.data.get("supervisor_comment")
        if supervisor_comment is not None:
            report.supervisor_comment = supervisor_comment
            report.save(
                update_fields=(
                    "status",
                    "reviewed_by",
                    "reviewed_at",
                    "supervisor_comment",
                    "updated_at",
                )
            )
        else:
            report.save(
                update_fields=(
                    "status",
                    "reviewed_by",
                    "reviewed_at",
                    "updated_at",
                )
            )
        record_model_change(
            actor=request.user,
            entity=report,
            action=AuditAction.STATUS_CHANGE,
            changed_fields=["status", "reviewed_by", "reviewed_at"],
            organization_id=report.project.organization_id,
            project_id=report.project_id,
        )
        return api_response(
            SiteReportSerializer(report).data,
            message=f"Site report {decision}.",
        )


class SiteReportActivityViewSet(viewsets.ModelViewSet):
    serializer_class = SiteReportActivitySerializer
    permission_classes = (SiteReportPermission,)

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        activity = serializer.save()
        return api_response(
            self.get_serializer(activity).data,
            message="Work activity created.",
            status_code=status.HTTP_201_CREATED,
        )

    def update(self, request: Request, *args, **kwargs) -> Response:
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        activity = serializer.save()
        return api_response(
            self.get_serializer(activity).data,
            message="Work activity updated.",
        )

    def partial_update(self, request: Request, *args, **kwargs) -> Response:
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def get_queryset(self):
        queryset = SiteReportActivity.objects.select_related(
            "report",
            "report__site",
            "work_package",
            "task",
        )
        report_id = self.request.query_params.get("report")
        if report_id:
            queryset = queryset.filter(report_id=report_id)
        site_id = self.request.query_params.get("site")
        if site_id:
            queryset = queryset.filter(report__site_id=site_id)
        if getattr(self.request.user, "is_superuser", False):
            return queryset
        assignments = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=(
                "site-reports-submit",
                "site-reports-review",
            ),
        )
        organization_ids = assignments.filter(
            project_id__isnull=True,
        ).values("organization_id")
        project_ids = assignments.filter(
            project_id__isnull=False,
        ).values("project_id")
        return queryset.filter(
            Q(report__project__organization_id__in=organization_ids)
            | Q(report__project_id__in=project_ids)
        ).distinct()


class WorkforcePermission(BasePermission):
    message = "You do not have permission to access workforce records."

    def has_permission(self, request, view) -> bool:
        if not getattr(request.user, "is_authenticated", False):
            return False
        if getattr(request.user, "is_superuser", False):
            return True

        view_action = getattr(view, "action", None)
        is_write = view_action in {"create", "update", "partial_update", "destroy"}
        permission_codes = (
            ("workforce-manage",)
            if is_write
            else ("workforce-view", "workforce-manage")
        )

        project = None
        is_deployment_view = (
            getattr(view, "serializer_class", None) is WorkforceDeploymentSerializer
        )
        if is_deployment_view:
            deployment_id = view.kwargs.get("pk")
            if deployment_id:
                deployment = WorkforceDeployment.objects.filter(
                    pk=deployment_id
                ).select_related("project").first()
                if deployment is not None:
                    project = deployment.project
            if project is None:
                project_id = request.data.get("project") or request.query_params.get(
                    "project"
                )
                if project_id:
                    project = Project.objects.filter(pk=project_id).first()
                    if project is None:
                        return False
        else:
            attendance_id = view.kwargs.get("pk")
            if attendance_id:
                attendance = AttendanceRecord.objects.filter(
                    pk=attendance_id
                ).select_related("deployment__project").first()
                if attendance is not None:
                    project = attendance.deployment.project
            if project is None:
                deployment_id = request.data.get("deployment")
                if deployment_id:
                    deployment = WorkforceDeployment.objects.filter(
                        pk=deployment_id
                    ).select_related("project").first()
                    if deployment is not None:
                        project = deployment.project
            if project is None:
                project_id = request.query_params.get("project")
                if project_id:
                    project = Project.objects.filter(pk=project_id).first()
                    if project is None:
                        return False
            if project is None:
                site_id = request.query_params.get("site")
                if site_id:
                    site = Site.objects.filter(pk=site_id).select_related("project").first()
                    if site is None:
                        return False
                    project = site.project

        if project is None:
            if view_action in {"list", "summary"}:
                return RoleAssignment.objects.filter(
                    user=request.user,
                    organization__is_active=True,
                    role__is_active=True,
                    role__permissions__code__in=permission_codes,
                ).exists()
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


def _summarize_attendance(queryset):
    aggregates = queryset.aggregate(
        total_records=Count("id"),
        total_hours=Coalesce(Sum("hours_worked"), Decimal("0.00")),
    )
    status_rows = queryset.values("status").annotate(count=Count("id"))
    status_counts = {choice: 0 for choice in AttendanceRecord.Status.values}
    for row in status_rows:
        status_counts[row["status"]] = row["count"]
    return {
        "total_records": aggregates["total_records"],
        "total_hours_worked": f"{aggregates['total_hours']:.2f}",
        "status_counts": status_counts,
    }


class WorkforceDeploymentViewSet(viewsets.ModelViewSet):
    serializer_class = WorkforceDeploymentSerializer
    permission_classes = (WorkforcePermission,)

    def get_queryset(self):
        queryset = WorkforceDeployment.objects.select_related(
            "project",
            "site",
            "report",
            "user",
            "worker",
            "work_package",
            "task",
            "contractor_assignment",
            "contractor_assignment__contractor",
        )
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        site_id = self.request.query_params.get("site")
        if site_id:
            queryset = queryset.filter(site_id=site_id)
        report_id = self.request.query_params.get("report")
        if report_id:
            queryset = queryset.filter(report_id=report_id)
        deployment_date = self.request.query_params.get("deployment_date")
        if deployment_date:
            queryset = queryset.filter(deployment_date=deployment_date)
        date_from = self.request.query_params.get("date_from")
        if date_from:
            queryset = queryset.filter(deployment_date__gte=date_from)
        date_to = self.request.query_params.get("date_to")
        if date_to:
            queryset = queryset.filter(deployment_date__lte=date_to)
        worker_id = self.request.query_params.get("worker")
        if worker_id:
            queryset = queryset.filter(worker_id=worker_id)
        user_id = self.request.query_params.get("user")
        if user_id:
            queryset = queryset.filter(user_id=user_id)
        work_package_id = self.request.query_params.get("work_package")
        if work_package_id:
            queryset = queryset.filter(work_package_id=work_package_id)
        task_id = self.request.query_params.get("task")
        if task_id:
            queryset = queryset.filter(task_id=task_id)
        contractor_assignment_id = self.request.query_params.get(
            "contractor_assignment"
        )
        if contractor_assignment_id:
            queryset = queryset.filter(
                contractor_assignment_id=contractor_assignment_id
            )
        if getattr(self.request.user, "is_superuser", False):
            return queryset
        assignments = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=(
                "workforce-view",
                "workforce-manage",
            ),
        )
        organization_ids = assignments.filter(
            project_id__isnull=True,
        ).values("organization_id")
        project_ids = assignments.filter(
            project_id__isnull=False,
        ).values("project_id")
        return queryset.filter(
            Q(project__organization_id__in=organization_ids)
            | Q(project_id__in=project_ids)
        ).distinct()

    def perform_create(self, serializer):
        deployment = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=deployment,
            action=AuditAction.CREATE,
            organization_id=deployment.project.organization_id,
            project_id=deployment.project_id,
        )

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return api_response(
            serializer.data,
            message="Workforce deployment created.",
            status_code=status.HTTP_201_CREATED,
        )

    def perform_update(self, serializer):
        deployment = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=deployment,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=deployment.project.organization_id,
            project_id=deployment.project_id,
        )

    def perform_destroy(self, instance):
        if (
            instance.report is not None
            and instance.report.status != SiteReport.Status.DRAFT
        ):
            from rest_framework.exceptions import ValidationError

            raise ValidationError(
                {
                    "report": (
                        "Workforce deployments cannot be deleted after report submission."
                    )
                }
            )
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
            organization_id=instance.project.organization_id,
            project_id=instance.project_id,
        )
        instance.delete()

    @action(detail=False, methods=("get",))
    def summary(self, request: Request) -> Response:
        deployments = self.get_queryset()
        counts = deployments.aggregate(
            total_deployments=Count("id"),
            worker_deployments=Count("id", filter=Q(worker__isnull=False)),
            user_deployments=Count("id", filter=Q(user__isnull=False)),
            contractor_linked_deployments=Count(
                "id", filter=Q(contractor_assignment__isnull=False)
            ),
            unique_workers=Count("worker", distinct=True),
            unique_users=Count("user", distinct=True),
        )
        attendance_summary = _summarize_attendance(
            AttendanceRecord.objects.filter(deployment__in=deployments)
        )
        return api_response(
            {
                **counts,
                "attendance": attendance_summary,
            },
            message="Workforce deployment summary.",
        )


class AttendanceRecordViewSet(viewsets.ModelViewSet):
    serializer_class = AttendanceRecordSerializer
    permission_classes = (WorkforcePermission,)

    def get_queryset(self):
        queryset = AttendanceRecord.objects.select_related(
            "deployment",
            "deployment__project",
            "deployment__site",
            "deployment__user",
            "deployment__worker",
            "deployment__work_package",
            "deployment__contractor_assignment",
            "report",
            "recorded_by",
        )
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(deployment__project_id=project_id)
        site_id = self.request.query_params.get("site")
        if site_id:
            queryset = queryset.filter(deployment__site_id=site_id)
        report_id = self.request.query_params.get("report")
        if report_id:
            queryset = queryset.filter(report_id=report_id)
        deployment_id = self.request.query_params.get("deployment")
        if deployment_id:
            queryset = queryset.filter(deployment_id=deployment_id)
        worker_id = self.request.query_params.get("worker")
        if worker_id:
            queryset = queryset.filter(deployment__worker_id=worker_id)
        user_id = self.request.query_params.get("user")
        if user_id:
            queryset = queryset.filter(deployment__user_id=user_id)
        work_package_id = self.request.query_params.get("work_package")
        if work_package_id:
            queryset = queryset.filter(deployment__work_package_id=work_package_id)
        contractor_assignment_id = self.request.query_params.get(
            "contractor_assignment"
        )
        if contractor_assignment_id:
            queryset = queryset.filter(
                deployment__contractor_assignment_id=contractor_assignment_id
            )
        attendance_status = self.request.query_params.get("status")
        if attendance_status:
            queryset = queryset.filter(status=attendance_status)
        attendance_date = self.request.query_params.get("attendance_date")
        if attendance_date:
            queryset = queryset.filter(attendance_date=attendance_date)
        date_from = self.request.query_params.get("date_from")
        if date_from:
            queryset = queryset.filter(attendance_date__gte=date_from)
        date_to = self.request.query_params.get("date_to")
        if date_to:
            queryset = queryset.filter(attendance_date__lte=date_to)
        if getattr(self.request.user, "is_superuser", False):
            return queryset
        assignments = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=(
                "workforce-view",
                "workforce-manage",
            ),
        )
        organization_ids = assignments.filter(
            project_id__isnull=True,
        ).values("organization_id")
        project_ids = assignments.filter(
            project_id__isnull=False,
        ).values("project_id")
        return queryset.filter(
            Q(deployment__project__organization_id__in=organization_ids)
            | Q(deployment__project_id__in=project_ids)
        ).distinct()

    def perform_create(self, serializer):
        attendance = serializer.save(recorded_by=self.request.user)
        record_model_change(
            actor=self.request.user,
            entity=attendance,
            action=AuditAction.CREATE,
            organization_id=attendance.deployment.project.organization_id,
            project_id=attendance.deployment.project_id,
        )

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return api_response(
            serializer.data,
            message="Attendance record created.",
            status_code=status.HTTP_201_CREATED,
        )

    def perform_update(self, serializer):
        attendance = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=attendance,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=attendance.deployment.project.organization_id,
            project_id=attendance.deployment.project_id,
        )

    def perform_destroy(self, instance):
        if (
            instance.report is not None
            and instance.report.status != SiteReport.Status.DRAFT
        ):
            from rest_framework.exceptions import ValidationError

            raise ValidationError(
                {"report": "Attendance cannot be deleted after report submission."}
            )
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
            organization_id=instance.deployment.project.organization_id,
            project_id=instance.deployment.project_id,
        )
        instance.delete()

    @action(detail=False, methods=("get",))
    def summary(self, request: Request) -> Response:
        return api_response(
            _summarize_attendance(self.get_queryset()),
            message="Attendance summary.",
        )


class EquipmentUsagePermission(BasePermission):
    message = "You do not have permission to access equipment usage records."

    def has_permission(self, request, view) -> bool:
        usage = None
        usage_id = view.kwargs.get("pk")
        if usage_id:
            usage = EquipmentUsage.objects.filter(pk=usage_id).select_related(
                "project"
            ).first()
        project = usage.project if usage is not None else None
        if project is None:
            project_id = request.data.get("project") or request.query_params.get(
                "project"
            )
            if project_id:
                project = Project.objects.filter(pk=project_id).first()
        if project is None:
            report_id = request.data.get("report") or request.query_params.get(
                "report"
            )
            if report_id:
                report = SiteReport.objects.filter(pk=report_id).select_related(
                    "project"
                ).first()
                if report is not None:
                    project = report.project
        if project is None:
            return False
        if getattr(request.user, "is_superuser", False):
            return True

        permission_code = (
            "equipment-manage"
            if getattr(view, "action", None)
            in {"create", "update", "partial_update", "destroy"}
            else "equipment-view"
        )
        return RoleAssignment.objects.filter(
            user=request.user,
            organization=project.organization,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code=permission_code,
        ).filter(
            Q(project_id__isnull=True) | Q(project_id=project.pk)
        ).exists()


class EquipmentUsageViewSet(viewsets.ModelViewSet):
    serializer_class = EquipmentUsageSerializer
    permission_classes = (EquipmentUsagePermission,)

    def get_queryset(self):
        queryset = EquipmentUsage.objects.select_related(
            "project",
            "report",
            "operator",
            "recorded_by",
        )
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        report_id = self.request.query_params.get("report")
        if report_id:
            queryset = queryset.filter(report_id=report_id)
        usage_date = self.request.query_params.get("usage_date")
        if usage_date:
            queryset = queryset.filter(usage_date=usage_date)
        if getattr(self.request.user, "is_superuser", False):
            return queryset

        assignments = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=("equipment-view", "equipment-manage"),
        )
        organization_ids = assignments.filter(
            project_id__isnull=True,
        ).values("organization_id")
        project_ids = assignments.filter(
            project_id__isnull=False,
        ).values("project_id")
        return queryset.filter(
            Q(project__organization_id__in=organization_ids)
            | Q(project_id__in=project_ids)
        ).distinct()

    def perform_create(self, serializer):
        usage = serializer.save(recorded_by=self.request.user)
        record_model_change(
            actor=self.request.user,
            entity=usage,
            action=AuditAction.CREATE,
            organization_id=usage.project.organization_id,
            project_id=usage.project_id,
        )

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return api_response(
            serializer.data,
            message="Equipment usage recorded.",
            status_code=status.HTTP_201_CREATED,
        )

    def perform_update(self, serializer):
        usage = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=usage,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=usage.project.organization_id,
            project_id=usage.project_id,
        )

    def perform_destroy(self, instance):
        if (
            instance.report is not None
            and instance.report.status != SiteReport.Status.DRAFT
        ):
            from rest_framework.exceptions import ValidationError

            raise ValidationError(
                {"report": "Equipment usage cannot be changed after report submission."}
            )
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
            organization_id=instance.project.organization_id,
            project_id=instance.project_id,
        )
        instance.delete()


class EquipmentCustodyPermission(BasePermission):
    message = "You do not have permission to access equipment custody records."

    def has_permission(self, request, view) -> bool:
        if not request.user.is_authenticated:
            return False
        if getattr(request.user, "is_superuser", False):
            return True
        action_name = getattr(view, "action", None)
        custody = None
        custody_id = view.kwargs.get("pk")
        if custody_id:
            custody = EquipmentCustody.objects.filter(pk=custody_id).select_related(
                "project"
            ).first()
        project = custody.project if custody is not None else None
        if project is None:
            project_id = request.data.get("project") or request.query_params.get(
                "project"
            )
            if project_id:
                project = Project.objects.filter(pk=project_id).first()
        if project is None:
            site_id = request.data.get("site") or request.query_params.get("site")
            if site_id:
                site = Site.objects.filter(pk=site_id).select_related("project").first()
                project = site.project if site is not None else None
        if project is None:
            return False

        permission_codes = (
            ("equipment-manage",)
            if action_name in {"create", "return_equipment"}
            else ("equipment-view", "equipment-manage")
        )
        return RoleAssignment.objects.filter(
            user=request.user,
            organization=project.organization,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=permission_codes,
        ).filter(Q(project_id__isnull=True) | Q(project_id=project.pk)).exists()


class EquipmentCustodyViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = EquipmentCustodySerializer
    permission_classes = (EquipmentCustodyPermission,)

    def get_queryset(self):
        queryset = EquipmentCustody.objects.select_related(
            "project",
            "site",
            "issued_to_user",
            "issued_to_worker",
            "issued_by",
            "returned_by",
        )
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        site_id = self.request.query_params.get("site")
        if site_id:
            queryset = queryset.filter(site_id=site_id)
        equipment_identifier = self.request.query_params.get("equipment_identifier")
        if equipment_identifier:
            queryset = queryset.filter(equipment_identifier=equipment_identifier)
        custodian_user = self.request.query_params.get("issued_to_user")
        if custodian_user:
            queryset = queryset.filter(issued_to_user_id=custodian_user)
        custodian_worker = self.request.query_params.get("issued_to_worker")
        if custodian_worker:
            queryset = queryset.filter(issued_to_worker_id=custodian_worker)
        status_filter = self.request.query_params.get("status")
        if status_filter == "issued":
            queryset = queryset.filter(returned_at__isnull=True)
        elif status_filter == "returned":
            queryset = queryset.filter(returned_at__isnull=False)
        elif status_filter:
            return queryset.none()

        if getattr(self.request.user, "is_superuser", False):
            return queryset
        assignments = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=("equipment-view", "equipment-manage"),
        )
        organization_ids = assignments.filter(
            project_id__isnull=True,
        ).values("organization_id")
        project_ids = assignments.filter(project_id__isnull=False).values("project_id")
        return queryset.filter(
            Q(project__organization_id__in=organization_ids)
            | Q(project_id__in=project_ids)
        ).distinct()

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        custody = serializer.save(issued_by=request.user)
        record_model_change(
            actor=request.user,
            entity=custody,
            action=AuditAction.CREATE,
            organization_id=custody.project.organization_id,
            project_id=custody.project_id,
        )
        return api_response(
            self.get_serializer(custody).data,
            message="Equipment issued into custody.",
            status_code=status.HTTP_201_CREATED,
        )

    def retrieve(self, request: Request, *args, **kwargs) -> Response:
        custody = self.get_object()
        return api_response(self.get_serializer(custody).data, message="Equipment custody record.")

    @action(detail=True, methods=("post",), url_path="return", url_name="return")
    @transaction.atomic
    def return_equipment(self, request: Request, pk=None) -> Response:
        custody = self.get_object()
        custody = EquipmentCustody.objects.select_for_update().select_related(
            "project", "site", "issued_to_user", "issued_to_worker", "issued_by", "returned_by"
        ).get(pk=custody.pk)
        if custody.is_returned:
            return api_response(
                None,
                message="Equipment has already been returned.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        serializer = EquipmentCustodyReturnSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        custody.returned_by = request.user
        custody.returned_at = timezone.now()
        custody.condition_in = serializer.validated_data.get("condition_in", "")
        custody.return_notes = serializer.validated_data.get("return_notes", "")
        custody.save(
            update_fields=(
                "returned_by",
                "returned_at",
                "condition_in",
                "return_notes",
            )
        )
        record_model_change(
            actor=request.user,
            entity=custody,
            action=AuditAction.STATUS_CHANGE,
            changed_fields=("returned_by", "returned_at", "condition_in", "return_notes"),
            organization_id=custody.project.organization_id,
            project_id=custody.project_id,
        )
        return api_response(
            self.get_serializer(custody).data,
            message="Equipment return recorded.",
        )


class MaterialConsumptionPermission(BasePermission):
    message = "You do not have permission to access material consumption records."

    def has_permission(self, request, view) -> bool:
        consumption = None
        consumption_id = view.kwargs.get("pk")
        if consumption_id:
            consumption = MaterialConsumption.objects.filter(
                pk=consumption_id
            ).select_related("project").first()
        project = consumption.project if consumption is not None else None
        if project is None:
            project_id = request.data.get("project") or request.query_params.get(
                "project"
            )
            if project_id:
                project = Project.objects.filter(pk=project_id).first()
        if project is None:
            site_id = request.data.get("site") or request.query_params.get("site")
            if site_id:
                site = Site.objects.filter(pk=site_id).select_related("project").first()
                project = site.project if site is not None else None
        if project is None:
            return False
        if getattr(request.user, "is_superuser", False):
            return True

        permission_codes = (
            ("materials-consumption-manage",)
            if getattr(view, "action", None)
            in {"create", "update", "partial_update", "destroy"}
            else ("materials-consumption-view", "materials-consumption-manage")
        )
        return RoleAssignment.objects.filter(
            user=request.user,
            organization=project.organization,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=permission_codes,
        ).filter(
            Q(project_id__isnull=True) | Q(project_id=project.pk)
        ).exists()


class MaterialConsumptionViewSet(viewsets.ModelViewSet):
    serializer_class = MaterialConsumptionSerializer
    permission_classes = (MaterialConsumptionPermission,)

    def get_queryset(self):
        queryset = MaterialConsumption.objects.select_related(
            "project",
            "site",
            "report",
            "work_package",
            "task",
            "allocation__material",
            "stock_movement",
            "recorded_by",
        )
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        site_id = self.request.query_params.get("site")
        if site_id:
            queryset = queryset.filter(site_id=site_id)
        report_id = self.request.query_params.get("report")
        if report_id:
            queryset = queryset.filter(report_id=report_id)
        work_package_id = self.request.query_params.get("work_package")
        if work_package_id:
            queryset = queryset.filter(work_package_id=work_package_id)
        consumption_date = self.request.query_params.get("consumption_date")
        if consumption_date:
            queryset = queryset.filter(consumption_date=consumption_date)
        if getattr(self.request.user, "is_superuser", False):
            return queryset

        assignments = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=(
                "materials-consumption-view",
                "materials-consumption-manage",
            ),
        )
        organization_ids = assignments.filter(
            project_id__isnull=True,
        ).values("organization_id")
        project_ids = assignments.filter(
            project_id__isnull=False,
        ).values("project_id")
        return queryset.filter(
            Q(project__organization_id__in=organization_ids)
            | Q(project_id__in=project_ids)
        ).distinct()

    def perform_create(self, serializer):
        consumption = serializer.save(recorded_by=self.request.user)
        movement = consume_material_allocation(
            allocation=consumption.allocation,
            quantity=consumption.quantity,
            actor=self.request.user,
            reference=f"consumption:{consumption.pk}",
            notes=consumption.notes,
        )
        consumption.stock_movement = movement
        consumption.save(update_fields=("stock_movement", "updated_at"))
        record_model_change(
            actor=self.request.user,
            entity=movement,
            action=AuditAction.CREATE,
            organization_id=consumption.project.organization_id,
            project_id=consumption.project_id,
        )
        record_model_change(
            actor=self.request.user,
            entity=consumption,
            action=AuditAction.CREATE,
            organization_id=consumption.project.organization_id,
            project_id=consumption.project_id,
        )

    @transaction.atomic
    def create(self, request: Request, *args, **kwargs) -> Response:
        allocation_id = request.data.get("allocation")
        if allocation_id:
            MaterialAllocation.objects.select_for_update().filter(pk=allocation_id).first()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return api_response(
            serializer.data,
            message="Material consumption recorded.",
            status_code=status.HTTP_201_CREATED,
        )

    def perform_update(self, serializer):
        consumption = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=consumption,
            action=AuditAction.UPDATE,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=consumption.project.organization_id,
            project_id=consumption.project_id,
        )

    def perform_destroy(self, instance):
        if instance.allocation_id is not None:
            from rest_framework.exceptions import ValidationError

            raise ValidationError(
                {"allocation": "Stock-linked consumption records cannot be deleted."}
            )
        if (
            instance.report is not None
            and instance.report.status != SiteReport.Status.DRAFT
        ):
            from rest_framework.exceptions import ValidationError

            raise ValidationError(
                {"report": "Material consumption cannot be changed after report submission."}
            )
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
            organization_id=instance.project.organization_id,
            project_id=instance.project_id,
        )
        instance.delete()


class SiteReportAttachmentViewSet(viewsets.ModelViewSet):
    serializer_class = SiteReportAttachmentSerializer
    permission_classes = (SiteReportPermission,)
    http_method_names = ("get", "post", "delete", "head", "options")
    file_content_types = {
        ".pdf": "application/pdf",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }

    def get_queryset(self):
        queryset = SiteReportAttachment.objects.select_related(
            "report",
            "report__site",
            "report__project",
            "uploaded_by",
        )
        report_id = self.request.query_params.get("report")
        if report_id:
            queryset = queryset.filter(report_id=report_id)
        site_id = self.request.query_params.get("site")
        if site_id:
            queryset = queryset.filter(report__site_id=site_id)
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(report__project_id=project_id)
        if getattr(self.request.user, "is_superuser", False):
            return queryset

        assignments = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=(
                "site-reports-submit",
                "site-reports-review",
            ),
        )
        organization_ids = assignments.filter(
            project_id__isnull=True,
        ).values("organization_id")
        project_ids = assignments.filter(
            project_id__isnull=False,
        ).values("project_id")
        return queryset.filter(
            Q(report__project__organization_id__in=organization_ids)
            | Q(report__project_id__in=project_ids)
        ).distinct()

    def perform_create(self, serializer):
        attachment = None
        try:
            with transaction.atomic():
                attachment = serializer.save(uploaded_by=self.request.user)
                record_model_change(
                    actor=self.request.user,
                    entity=attachment,
                    action=AuditAction.CREATE,
                    organization_id=attachment.report.project.organization_id,
                    project_id=attachment.report.project_id,
                )
        except Exception:
            if attachment is not None:
                default_storage.delete(attachment.storage_name)
            raise

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return api_response(
            serializer.data,
            message="Site report attachment uploaded.",
            status_code=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=("get",))
    def download(self, request: Request, pk=None):
        attachment = self.get_object()
        try:
            file_handle = default_storage.open(attachment.storage_name, "rb")
        except FileNotFoundError as error:
            from rest_framework.exceptions import NotFound

            raise NotFound("Site report attachment is no longer available.") from error
        response = FileResponse(
            file_handle,
            as_attachment=True,
            filename=attachment.file_name,
            content_type=self.file_content_types[attachment.file_extension],
        )
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "private, no-store"
        return response

    def perform_destroy(self, instance):
        if instance.report.status != SiteReport.Status.DRAFT:
            from rest_framework.exceptions import ValidationError

            raise ValidationError(
                {"report": "Attachments cannot be deleted after report submission."}
            )
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
            organization_id=instance.report.project.organization_id,
            project_id=instance.report.project_id,
        )
        instance.delete()


class SiteObservationPermission(BasePermission):
    message = "You do not have permission to access this site observation."

    def has_permission(self, request, view) -> bool:
        observation = None
        observation_id = view.kwargs.get("pk")
        if observation_id:
            observation = SiteObservation.objects.filter(
                pk=observation_id
            ).select_related("report__project").first()
        report_id = (
            observation.report_id
            if observation is not None
            else request.data.get("report") or request.query_params.get("report")
        )
        report = None
        if report_id:
            report = SiteReport.objects.filter(pk=report_id).select_related(
                "project"
            ).first()
        project = report.project if report is not None else None
        if project is None:
            project_id = request.data.get("project") or request.query_params.get(
                "project"
            )
            if project_id:
                project = Project.objects.filter(pk=project_id).first()
        if project is None:
            site_id = request.query_params.get("site")
            if site_id:
                site = Site.objects.filter(pk=site_id).select_related("project").first()
                if site is not None:
                    project = site.project
        if project is None:
            return False
        if getattr(request.user, "is_superuser", False):
            return True

        category = (
            observation.category
            if observation is not None
            else request.data.get("category") or request.query_params.get("category")
        )
        is_write = getattr(view, "action", None) in {
            "create",
            "update",
            "partial_update",
            "destroy",
        }
        if category == SiteObservation.Category.ISSUE:
            permission_codes = (
                ("issues-manage",)
                if is_write
                else ("issues-view", "issues-manage")
            )
        elif category in {
            SiteObservation.Category.QUALITY,
            SiteObservation.Category.SAFETY,
        }:
            permission_codes = (
                ("quality-manage",)
                if is_write
                else ("quality-view", "quality-manage")
            )
        else:
            permission_codes = (
                "issues-manage",
                "quality-manage",
            ) if is_write else (
                "issues-view",
                "issues-manage",
                "quality-view",
                "quality-manage",
            )
        return RoleAssignment.objects.filter(
            user=request.user,
            organization=project.organization,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=permission_codes,
        ).filter(
            Q(project_id__isnull=True) | Q(project_id=project.pk)
        ).exists()


class SiteObservationViewSet(viewsets.ModelViewSet):
    serializer_class = SiteObservationSerializer
    permission_classes = (SiteObservationPermission,)

    def get_queryset(self):
        queryset = SiteObservation.objects.select_related(
            "report",
            "report__site",
            "report__project",
            "work_package",
            "task",
            "assigned_to",
            "reported_by",
        )
        report_id = self.request.query_params.get("report")
        if report_id:
            queryset = queryset.filter(report_id=report_id)
        site_id = self.request.query_params.get("site")
        if site_id:
            queryset = queryset.filter(report__site_id=site_id)
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(report__project_id=project_id)
        category = self.request.query_params.get("category")
        if category:
            queryset = queryset.filter(category=category)
        observation_status = self.request.query_params.get("status")
        if observation_status:
            queryset = queryset.filter(status=observation_status)
        severity = self.request.query_params.get("severity")
        if severity:
            queryset = queryset.filter(severity=severity)
        if getattr(self.request.user, "is_superuser", False):
            return queryset

        assignments = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
        )
        quality_assignments = assignments.filter(
            role__permissions__code__in=("quality-view", "quality-manage"),
        )
        issue_assignments = assignments.filter(
            role__permissions__code__in=("issues-view", "issues-manage"),
        )
        quality_organization_ids = quality_assignments.filter(
            project_id__isnull=True,
        ).values("organization_id")
        quality_project_ids = quality_assignments.filter(
            project_id__isnull=False,
        ).values("project_id")
        issue_organization_ids = issue_assignments.filter(
            project_id__isnull=True,
        ).values("organization_id")
        issue_project_ids = issue_assignments.filter(
            project_id__isnull=False,
        ).values("project_id")
        return queryset.filter(
            (
                Q(category__in=(
                    SiteObservation.Category.QUALITY,
                    SiteObservation.Category.SAFETY,
                ))
                & (
                    Q(report__project__organization_id__in=quality_organization_ids)
                    | Q(report__project_id__in=quality_project_ids)
                )
            )
            | (
                Q(category=SiteObservation.Category.ISSUE)
                & (
                    Q(report__project__organization_id__in=issue_organization_ids)
                    | Q(report__project_id__in=issue_project_ids)
                )
            )
        ).distinct()

    def perform_create(self, serializer):
        observation = serializer.save(reported_by=self.request.user)
        record_model_change(
            actor=self.request.user,
            entity=observation,
            action=AuditAction.CREATE,
            organization_id=observation.report.project.organization_id,
            project_id=observation.report.project_id,
        )

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return api_response(
            serializer.data,
            message="Site observation recorded.",
            status_code=status.HTTP_201_CREATED,
        )

    def perform_update(self, serializer):
        action = (
            AuditAction.STATUS_CHANGE
            if "status" in serializer.validated_data
            else AuditAction.UPDATE
        )
        observation = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=observation,
            action=action,
            changed_fields=list(serializer.validated_data.keys()),
            organization_id=observation.report.project.organization_id,
            project_id=observation.report.project_id,
        )

    def perform_destroy(self, instance):
        if instance.report.status != SiteReport.Status.DRAFT:
            raise ValidationError(
                {"report": "Observations cannot be deleted after report submission."}
            )
        try:
            with transaction.atomic():
                record_model_change(
                    actor=self.request.user,
                    entity=instance,
                    action=AuditAction.DELETE,
                    organization_id=instance.report.project.organization_id,
                    project_id=instance.report.project_id,
                )
                instance.delete()
        except ProtectedError as error:
            raise ValidationError(
                {"corrective_actions": "Delete linked corrective actions before deleting this observation."}
            ) from error
