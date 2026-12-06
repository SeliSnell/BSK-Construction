from rest_framework.routers import DefaultRouter

from apps.site_operations.views import (
    AttendanceRecordViewSet,
    WorkforceDeploymentViewSet,
)

from .views import WorkerViewSet

router = DefaultRouter()
router.register("workers", WorkerViewSet, basename="worker")
router.register("deployments", WorkforceDeploymentViewSet, basename="workforce-deployment")
router.register("attendance", AttendanceRecordViewSet, basename="attendance-record")

urlpatterns = router.urls
