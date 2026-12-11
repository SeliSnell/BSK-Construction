from rest_framework.routers import DefaultRouter

from .views import (
    AttendanceRecordViewSet,
    EquipmentCustodyViewSet,
    EquipmentUsageViewSet,
    MaterialConsumptionViewSet,
    SiteReportActivityViewSet,
    SiteReportAttachmentViewSet,
    SiteReportViewSet,
    SiteObservationViewSet,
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
router.register(
    "equipment-usage",
    EquipmentUsageViewSet,
    basename="equipment-usage",
)
router.register(
    "equipment-custody",
    EquipmentCustodyViewSet,
    basename="equipment-custody",
)
router.register(
    "material-consumption",
    MaterialConsumptionViewSet,
    basename="material-consumption",
)
router.register(
    "attachments",
    SiteReportAttachmentViewSet,
    basename="site-report-attachment",
)
router.register(
    "observations",
    SiteObservationViewSet,
    basename="site-observation",
)

urlpatterns = router.urls
