"""Sales URL routes."""

from __future__ import annotations

from rest_framework.routers import DefaultRouter

from apps.sales.views import CreditNoteViewSet, SalesInvoiceViewSet

router = DefaultRouter()
router.register("invoices", SalesInvoiceViewSet, basename="sales-invoice")
router.register("credit-notes", CreditNoteViewSet, basename="credit-note")

urlpatterns = router.urls
