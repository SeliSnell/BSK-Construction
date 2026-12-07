from rest_framework.routers import DefaultRouter

from .views import CorrectiveActionViewSet, QualityInspectionViewSet


router = DefaultRouter()
router.register("inspections", QualityInspectionViewSet, basename="quality-inspection")
router.register("corrective-actions", CorrectiveActionViewSet, basename="corrective-action")

urlpatterns = router.urls
