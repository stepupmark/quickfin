"""Taxation URL routes (GST masters)."""

from __future__ import annotations

from rest_framework.routers import DefaultRouter

from apps.taxation.views import HSNCodeViewSet, TaxRateViewSet

router = DefaultRouter()
router.register("tax-rates", TaxRateViewSet, basename="tax-rate")
router.register("hsn-codes", HSNCodeViewSet, basename="hsn-code")

urlpatterns = router.urls
