from rest_framework.routers import DefaultRouter

from .views import ContractorProgressSubmissionViewSet, ContractViewSet

router = DefaultRouter()
router.register("contracts", ContractViewSet, basename="contract")
router.register(
    "progress-submissions",
    ContractorProgressSubmissionViewSet,
    basename="contractor-progress-submission",
)

urlpatterns = router.urls
