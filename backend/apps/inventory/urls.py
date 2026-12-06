from rest_framework.routers import DefaultRouter

from .views import (
    MaterialViewSet,
    MaterialAllocationViewSet,
    StockBalanceViewSet,
    StockLocationViewSet,
    StockMovementViewSet,
)

router = DefaultRouter()
router.register("materials", MaterialViewSet, basename="material")
router.register("stock-locations", StockLocationViewSet, basename="stock-location")
router.register("stock-balances", StockBalanceViewSet, basename="stock-balance")
router.register("stock-movements", StockMovementViewSet, basename="stock-movement")
router.register("material-allocations", MaterialAllocationViewSet, basename="material-allocation")
urlpatterns = router.urls
