from django.db.models import Q
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.models import RoleAssignment
from apps.audit.models import AuditAction
from apps.audit.services import record_model_change
from apps.projects.models import Project
from config.api.responses import api_response

from .models import (
    AttendanceRecord,
    SiteReport,
    SiteReportActivity,
    WorkforceDeployment,
)
from .serializers import (
    AttendanceRecordSerializer,
    SiteReportActivitySerializer,
    SiteReportSerializer,
    WorkforceDeploymentSerializer,
)


class SiteReportPermission(BasePermission):
    message = "You do not have permission to access this site report."

    def has_permission(self, request, view) -> bool:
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
                report_id = request.data.get("report")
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
            "submitted_by",
            "reviewed_by",
        )
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        report_type = self.request.query_params.get("report_type")
        if report_type:
            queryset = queryset.filter(report_type=report_type)
        report_status = self.request.query_params.get("status")
        if report_status:
            queryset = queryset.filter(status=report_status)
        report_date = self.request.query_params.get("report_date")
        if report_date:
            queryset = queryset.filter(report_date=report_date)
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
            from rest_framework.exceptions import ValidationError

            raise ValidationError(
                {"status": "Submitted or reviewed reports cannot be deleted."}
            )
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
            organization_id=instance.project.organization_id,
            project_id=instance.project_id,
        )
        instance.delete()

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

    def get_queryset(self):
        queryset = SiteReportActivity.objects.select_related(
            "report",
            "work_package",
            "task",
        )
        report_id = self.request.query_params.get("report")
        if report_id:
            queryset = queryset.filter(report_id=report_id)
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
        project = None
        if getattr(view, "basename", None) == "workforce-deployment":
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
        if getattr(request.user, "is_superuser", False):
            return True
        permission_code = (
            "workforce-manage"
            if getattr(view, "action", None)
            in {"create", "update", "partial_update", "destroy"}
            else "workforce-view"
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


class WorkforceDeploymentViewSet(viewsets.ModelViewSet):
    serializer_class = WorkforceDeploymentSerializer
    permission_classes = (WorkforcePermission,)

    def get_queryset(self):
        queryset = WorkforceDeployment.objects.select_related(
            "project",
            "report",
            "user",
        )
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(project_id=project_id)
        report_id = self.request.query_params.get("report")
        if report_id:
            queryset = queryset.filter(report_id=report_id)
        deployment_date = self.request.query_params.get("deployment_date")
        if deployment_date:
            queryset = queryset.filter(deployment_date=deployment_date)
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
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
            organization_id=instance.project.organization_id,
            project_id=instance.project_id,
        )
        instance.delete()


class AttendanceRecordViewSet(viewsets.ModelViewSet):
    serializer_class = AttendanceRecordSerializer
    permission_classes = (WorkforcePermission,)

    def get_queryset(self):
        queryset = AttendanceRecord.objects.select_related(
            "deployment",
            "deployment__project",
            "report",
            "recorded_by",
        )
        project_id = self.request.query_params.get("project")
        if project_id:
            queryset = queryset.filter(deployment__project_id=project_id)
        report_id = self.request.query_params.get("report")
        if report_id:
            queryset = queryset.filter(report_id=report_id)
        attendance_date = self.request.query_params.get("attendance_date")
        if attendance_date:
            queryset = queryset.filter(attendance_date=attendance_date)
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
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
            organization_id=instance.deployment.project.organization_id,
            project_id=instance.deployment.project_id,
        )
        instance.delete()
