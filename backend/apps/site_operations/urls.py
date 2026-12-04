from rest_framework.routers import DefaultRouter

from .views import (
    AttendanceRecordViewSet,
    SiteReportActivityViewSet,
    SiteReportViewSet,
    WorkforceDeploymentViewSet,
)


router = DefaultRouter()
router.register("reports", SiteReportViewSet, basename="site-report")
router.register("activities", SiteReportActivityViewSet, basename="site-report-activity")
router.register(
    "workforce-deployments",
    WorkforceDeploymentViewSet,
    basename="workforce-deployment",
)
router.register(
    "attendance",
    AttendanceRecordViewSet,
    basename="attendance-record",
)

urlpatterns = router.urls
