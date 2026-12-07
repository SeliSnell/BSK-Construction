from rest_framework.routers import DefaultRouter

from .views import IssueViewSet, RiskViewSet


router = DefaultRouter()
router.register("issues", IssueViewSet, basename="registered-issue")
router.register("risks", RiskViewSet, basename="registered-risk")

urlpatterns = router.urls
