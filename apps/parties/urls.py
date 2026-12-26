"""Party URL routes."""

from __future__ import annotations

from rest_framework.routers import DefaultRouter

from apps.parties.views import CustomerViewSet, SupplierViewSet

router = DefaultRouter()
router.register("customers", CustomerViewSet, basename="customer")
router.register("suppliers", SupplierViewSet, basename="supplier")

urlpatterns = router.urls
