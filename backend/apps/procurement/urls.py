from rest_framework.routers import DefaultRouter

from .purchase_views import PurchaseOrderViewSet, PurchaseRequestViewSet
from .delivery_views import DeliveryViewSet
from .views import MaterialRequestViewSet, SupplierViewSet

router = DefaultRouter()
router.register("suppliers", SupplierViewSet, basename="supplier")
router.register("material-requests", MaterialRequestViewSet, basename="material-request")
router.register("purchase-requests", PurchaseRequestViewSet, basename="purchase-request")
router.register("purchase-orders", PurchaseOrderViewSet, basename="purchase-order")
router.register("deliveries", DeliveryViewSet, basename="delivery")
urlpatterns = router.urls
