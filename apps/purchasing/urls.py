"""Purchasing URL routes."""

from __future__ import annotations

from rest_framework.routers import DefaultRouter

from apps.purchasing.views import DebitNoteViewSet, PurchaseBillViewSet

router = DefaultRouter()
router.register("bills", PurchaseBillViewSet, basename="purchase-bill")
router.register("debit-notes", DebitNoteViewSet, basename="debit-note")

urlpatterns = router.urls
