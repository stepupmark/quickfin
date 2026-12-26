"""Tenants URL routes."""

from __future__ import annotations

from rest_framework.routers import DefaultRouter

from apps.tenants.views import (
    AccountingPeriodViewSet,
    FinancialYearViewSet,
    OrganizationViewSet,
)

router = DefaultRouter()
router.register("organizations", OrganizationViewSet, basename="organization")
router.register("financial-years", FinancialYearViewSet, basename="financial-year")
router.register("accounting-periods", AccountingPeriodViewSet, basename="accounting-period")

urlpatterns = router.urls
