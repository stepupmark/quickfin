"""Read-only queries for sales documents.

As elsewhere, every query filters by ``organization_id`` explicitly rather than relying
on the request context, so a selector can never be the thing that leaks across tenants.
"""

from __future__ import annotations

import uuid
from datetime import date

from django.db.models import Q

from apps.sales.models import CreditNote, SalesInvoice

#: Maps the public document kind onto the model that owns it.
DOCUMENT_MODELS = {"INVOICE": SalesInvoice, "CREDIT_NOTE": CreditNote}


def _as_uuid(value):
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


def _base(model, organization_id):
    return model.all_objects.filter(organization_id=_as_uuid(organization_id))


# --- Invoices -------------------------------------------------------------------


def get_sales_invoice(organization_id, document_id) -> SalesInvoice | None:
    return (
        _base(SalesInvoice, organization_id)
        .select_related("customer", "journal_entry", "posted_by")
        .prefetch_related("lines__revenue_account", "lines__tax_rate")
        .filter(pk=document_id)
        .first()
    )


def list_sales_invoices(
    organization_id,
    *,
    status: str | None = None,
    customer_id=None,
    date_from: date | None = None,
    date_to: date | None = None,
    supply_type: str | None = None,
    search: str | None = None,
):
    queryset = _base(SalesInvoice, organization_id)
    if status:
        queryset = queryset.filter(status=status)
    if customer_id:
        queryset = queryset.filter(customer_id=customer_id)
    if date_from:
        queryset = queryset.filter(document_date__gte=date_from)
    if date_to:
        queryset = queryset.filter(document_date__lte=date_to)
    if supply_type:
        queryset = queryset.filter(supply_type=supply_type)
    if search:
        queryset = queryset.filter(
            Q(number__icontains=search)
            | Q(reference__icontains=search)
            | Q(customer__name__icontains=search)
        )
    return queryset.select_related("customer").prefetch_related("lines")


# --- Credit notes ---------------------------------------------------------------


def get_credit_note(organization_id, document_id) -> CreditNote | None:
    return (
        _base(CreditNote, organization_id)
        .select_related("customer", "against_invoice", "journal_entry", "posted_by")
        .prefetch_related("lines__revenue_account", "lines__tax_rate")
        .filter(pk=document_id)
        .first()
    )


def list_credit_notes(
    organization_id,
    *,
    status: str | None = None,
    customer_id=None,
    date_from: date | None = None,
    date_to: date | None = None,
    supply_type: str | None = None,
    search: str | None = None,
):
    queryset = _base(CreditNote, organization_id)
    if status:
        queryset = queryset.filter(status=status)
    if customer_id:
        queryset = queryset.filter(customer_id=customer_id)
    if date_from:
        queryset = queryset.filter(document_date__gte=date_from)
    if date_to:
        queryset = queryset.filter(document_date__lte=date_to)
    if supply_type:
        queryset = queryset.filter(supply_type=supply_type)
    if search:
        queryset = queryset.filter(
            Q(number__icontains=search)
            | Q(reference__icontains=search)
            | Q(customer__name__icontains=search)
        )
    return queryset.select_related("customer").prefetch_related("lines")
