from django.db.models import Q
from rest_framework import status, viewsets
from rest_framework.permissions import BasePermission

from apps.accounts.models import RoleAssignment
from apps.audit.models import AuditAction
from apps.audit.services import record_model_change
from config.api.responses import api_response

from .models import Worker
from .serializers import WorkerSerializer


class WorkerPermission(BasePermission):
    message = "You do not have permission to access workforce records."

    def has_permission(self, request, view) -> bool:
        if not getattr(request.user, "is_authenticated", False):
            return False
        if getattr(request.user, "is_superuser", False):
            return True

        action = getattr(view, "action", None)
        permission_code = (
            "workforce-manage"
            if action in {"create", "update", "partial_update", "destroy"}
            else "workforce-view"
        )

        # For list: allow any user with the permission in any active org.
        # get_queryset() scopes to their orgs.
        if action == "list":
            return RoleAssignment.objects.filter(
                user=request.user,
                organization__is_active=True,
                role__is_active=True,
                role__permissions__code=permission_code,
            ).exists()

        # For create: check the submitted organization.
        if action == "create":
            organization_id = request.data.get("organization")
            if not organization_id:
                return False
            return RoleAssignment.objects.filter(
                user=request.user,
                organization_id=organization_id,
                organization__is_active=True,
                role__is_active=True,
                role__permissions__code=permission_code,
            ).filter(
                Q(project_id__isnull=True) | Q(project_id__isnull=False)
            ).exists()

        # For retrieve/update/destroy: resolve org from the existing worker record.
        worker_pk = view.kwargs.get("pk")
        if not worker_pk:
            return False
        worker = Worker.objects.filter(pk=worker_pk).first()
        if worker is None:
            return False
        return RoleAssignment.objects.filter(
            user=request.user,
            organization_id=worker.organization_id,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code=permission_code,
        ).filter(
            Q(project_id__isnull=True) | Q(project_id__isnull=False)
        ).exists()


class WorkerViewSet(viewsets.ModelViewSet):
    serializer_class = WorkerSerializer
    permission_classes = (WorkerPermission,)

    def get_queryset(self):
        queryset = Worker.objects.select_related("organization", "department")

        # Filter by explicit query params.
        organization_id = self.request.query_params.get("organization")
        if organization_id:
            queryset = queryset.filter(organization_id=organization_id)

        department_id = self.request.query_params.get("department")
        if department_id:
            queryset = queryset.filter(department_id=department_id)

        status_filter = self.request.query_params.get("status")
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        employment_type = self.request.query_params.get("employment_type")
        if employment_type:
            queryset = queryset.filter(employment_type=employment_type)

        is_active = self.request.query_params.get("is_active")
        if is_active is not None:
            queryset = queryset.filter(is_active=is_active.lower() in {"1", "true", "yes"})

        search = self.request.query_params.get("search")
        if search:
            queryset = queryset.filter(
                Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
                | Q(employee_id__icontains=search)
                | Q(job_title__icontains=search)
            )

        if getattr(self.request.user, "is_superuser", False):
            return queryset

        # Scope to organizations where the user has any workforce permission.
        assignments = RoleAssignment.objects.filter(
            user=self.request.user,
            organization__is_active=True,
            role__is_active=True,
            role__permissions__code__in=("workforce-view", "workforce-manage"),
        )
        organization_ids = assignments.values("organization_id")
        return queryset.filter(organization_id__in=organization_ids).distinct()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        worker = serializer.save()
        record_model_change(
            actor=request.user,
            entity=worker,
            action=AuditAction.CREATE,
            organization_id=worker.organization_id,
        )
        return api_response(
            serializer.data,
            message="Worker created.",
            status_code=status.HTTP_201_CREATED,
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return api_response(serializer.data, message="Worker record.")

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return api_response(serializer.data, message="Worker updated.")

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        self.perform_destroy(instance)
        return api_response(None, message="Worker deleted.", status_code=status.HTTP_204_NO_CONTENT)

    def perform_update(self, serializer):
        worker = serializer.save()
        record_model_change(
            actor=self.request.user,
            entity=worker,
            action=AuditAction.UPDATE,
            organization_id=worker.organization_id,
        )

    def perform_destroy(self, instance):
        record_model_change(
            actor=self.request.user,
            entity=instance,
            action=AuditAction.DELETE,
            organization_id=instance.organization_id,
        )
        instance.delete()
