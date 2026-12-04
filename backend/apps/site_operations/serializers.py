from rest_framework import serializers

from django.contrib.auth import get_user_model

from apps.projects.models import Project, Task, WorkPackage

from .models import (
    AttendanceRecord,
    SiteReport,
    SiteReportActivity,
    WorkforceDeployment,
)


class SiteReportSerializer(serializers.ModelSerializer):
    project = serializers.PrimaryKeyRelatedField(
        queryset=Project.objects.filter(is_active=True),
    )

    class Meta:
        model = SiteReport
        fields = (
            "id",
            "project",
            "report_type",
            "report_date",
            "period_start",
            "period_end",
            "weather",
            "work_summary",
            "work_in_progress",
            "challenges",
            "delays",
            "safety_observations",
            "quality_observations",
            "supervisor_comment",
            "status",
            "submitted_by",
            "submitted_at",
            "reviewed_by",
            "reviewed_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "status",
            "submitted_by",
            "submitted_at",
            "reviewed_by",
            "reviewed_at",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs):
        report_type = attrs.get(
            "report_type",
            getattr(self.instance, "report_type", None),
        )
        period_start = attrs.get(
            "period_start",
            getattr(self.instance, "period_start", None),
        )
        period_end = attrs.get(
            "period_end",
            getattr(self.instance, "period_end", None),
        )
        if report_type != SiteReport.ReportType.DAILY:
            if period_start is None or period_end is None:
                raise serializers.ValidationError(
                    {
                        "period_end":
                            "Periodic reports require both period start and period end."
                    }
                )
        if period_start and period_end and period_end < period_start:
            raise serializers.ValidationError(
                {"period_end": "Period end cannot be before period start."}
            )
        if self.instance is not None and self.instance.status != SiteReport.Status.DRAFT:
            raise serializers.ValidationError(
                {"status": "Submitted or reviewed reports cannot be edited."}
            )
        return attrs


class SiteReportActivitySerializer(serializers.ModelSerializer):
    report = serializers.PrimaryKeyRelatedField(
        queryset=SiteReport.objects.all(),
    )
    work_package = serializers.PrimaryKeyRelatedField(
        queryset=WorkPackage.objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )
    task = serializers.PrimaryKeyRelatedField(
        queryset=Task.objects.filter(is_active=True),
        allow_null=True,
        required=False,
    )

    class Meta:
        model = SiteReportActivity
        fields = (
            "id",
            "report",
            "work_package",
            "task",
            "description",
            "work_completed",
            "work_in_progress",
            "quantity",
            "unit",
            "sequence",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs):
        report = attrs.get("report", getattr(self.instance, "report", None))
        work_package = attrs.get(
            "work_package",
            getattr(self.instance, "work_package", None),
        )
        task = attrs.get("task", getattr(self.instance, "task", None))
        if work_package is not None and work_package.project_id != report.project_id:
            raise serializers.ValidationError(
                {"work_package": "Work package must belong to the report project."}
            )
        if task is not None and task.project_id != report.project_id:
            raise serializers.ValidationError(
                {"task": "Task must belong to the report project."}
            )
        if report.status != SiteReport.Status.DRAFT:
            raise serializers.ValidationError(
                {"report": "Activities cannot be changed after submission."}
            )
        return attrs


class WorkforceDeploymentSerializer(serializers.ModelSerializer):
    project = serializers.PrimaryKeyRelatedField(
        queryset=Project.objects.filter(is_active=True),
    )
    report = serializers.PrimaryKeyRelatedField(
        queryset=SiteReport.objects.all(),
        allow_null=True,
        required=False,
    )
    user = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.filter(is_active=True),
    )

    class Meta:
        model = WorkforceDeployment
        fields = (
            "id",
            "project",
            "report",
            "user",
            "role_title",
            "shift",
            "deployment_date",
            "notes",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs):
        project = attrs.get("project", getattr(self.instance, "project", None))
        report = attrs.get("report", getattr(self.instance, "report", None))
        if report is not None and report.project_id != getattr(project, "pk", None):
            raise serializers.ValidationError(
                {"report": "Site report must belong to the selected project."}
            )
        return attrs


class AttendanceRecordSerializer(serializers.ModelSerializer):
    deployment = serializers.PrimaryKeyRelatedField(
        queryset=WorkforceDeployment.objects.all(),
    )
    report = serializers.PrimaryKeyRelatedField(
        queryset=SiteReport.objects.all(),
    )

    class Meta:
        model = AttendanceRecord
        fields = (
            "id",
            "deployment",
            "report",
            "attendance_date",
            "status",
            "check_in",
            "check_out",
            "hours_worked",
            "notes",
            "recorded_by",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "recorded_by",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs):
        deployment = attrs.get(
            "deployment",
            getattr(self.instance, "deployment", None),
        )
        report = attrs.get("report", getattr(self.instance, "report", None))
        if deployment is not None and report is not None:
            if deployment.project_id != report.project_id:
                raise serializers.ValidationError(
                    {"report": "Attendance report must match the deployment project."}
                )
            if report.report_date != deployment.deployment_date:
                raise serializers.ValidationError(
                    {"report": "Attendance report date must match deployment date."}
                )
            if self.instance is None:
                if hasattr(report, "status") and report.status != SiteReport.Status.DRAFT:
                    raise serializers.ValidationError(
                        {"report": "Attendance cannot be added after report submission."}
                    )

        attendance_date = attrs.get(
            "attendance_date",
            getattr(self.instance, "attendance_date", None),
        )
        check_in = attrs.get("check_in", getattr(self.instance, "check_in", None))
        check_out = attrs.get("check_out", getattr(self.instance, "check_out", None))
        if attendance_date and deployment is not None:
            if attendance_date != deployment.deployment_date:
                raise serializers.ValidationError(
                    {"attendance_date": "Attendance date must match deployment date."}
                )
        if check_in and check_out and check_out < check_in:
            raise serializers.ValidationError(
                {"check_out": "Check-out cannot be before check-in."}
            )
        hours_worked = attrs.get(
            "hours_worked",
            getattr(self.instance, "hours_worked", 0),
        )
        if hours_worked < 0:
            raise serializers.ValidationError(
                {"hours_worked": "Hours worked cannot be negative."}
            )
        return attrs
