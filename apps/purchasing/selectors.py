"""Read-only queries for purchasing documents.

As elsewhere, every query filters by ``organization_id`` explicitly rather than relying
on the request context, so a selector can never be the thing that leaks across tenants.
"""

from __future__ import annotations

import uuid
from datetime import date

from django.db.models import Q

from apps.purchasing.models import DebitNote, PurchaseBill

#: Maps the public document kind onto the model that owns it.
DOCUMENT_MODELS = {"BILL": PurchaseBill, "DEBIT_NOTE": DebitNote}


def _as_uuid(value):
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


def _base(model, organization_id):
    return model.all_objects.filter(organization_id=_as_uuid(organization_id))


# --- Bills ----------------------------------------------------------------------


def get_purchase_bill(organization_id, document_id) -> PurchaseBill | None:
    return (
        _base(PurchaseBill, organization_id)
        .select_related("supplier", "journal_entry", "posted_by")
        .prefetch_related("lines__expense_account", "lines__tax_rate")
        .filter(pk=document_id)
        .first()
    )


def list_purchase_bills(
    organization_id,
    *,
    status: str | None = None,
    supplier_id=None,
    date_from: date | None = None,
    date_to: date | None = None,
    supply_type: str | None = None,
    itc_eligible: bool | None = None,
    search: str | None = None,
):
    queryset = _base(PurchaseBill, organization_id)
    if status:
        queryset = queryset.filter(status=status)
    if supplier_id:
        queryset = queryset.filter(supplier_id=supplier_id)
    if date_from:
        queryset = queryset.filter(document_date__gte=date_from)
    if date_to:
        queryset = queryset.filter(document_date__lte=date_to)
    if supply_type:
        queryset = queryset.filter(supply_type=supply_type)
    if itc_eligible is not None:
        queryset = queryset.filter(itc_eligible=itc_eligible)
    if search:
        queryset = queryset.filter(
            Q(number__icontains=search)
            | Q(reference__icontains=search)
            | Q(supplier_bill_no__icontains=search)
            | Q(supplier__name__icontains=search)
        )
    return queryset.select_related("supplier").prefetch_related("lines")


# --- Debit notes ----------------------------------------------------------------


def get_debit_note(organization_id, document_id) -> DebitNote | None:
    return (
        _base(DebitNote, organization_id)
        .select_related("supplier", "against_bill", "journal_entry", "posted_by")
        .prefetch_related("lines__expense_account", "lines__tax_rate")
        .filter(pk=document_id)
        .first()
    )


def list_debit_notes(
    organization_id,
    *,
    status: str | None = None,
    supplier_id=None,
    date_from: date | None = None,
    date_to: date | None = None,
    supply_type: str | None = None,
    search: str | None = None,
):
    queryset = _base(DebitNote, organization_id)
    if status:
        queryset = queryset.filter(status=status)
    if supplier_id:
        queryset = queryset.filter(supplier_id=supplier_id)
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
            | Q(supplier_bill_no__icontains=search)
            | Q(supplier__name__icontains=search)
        )
    return queryset.select_related("supplier").prefetch_related("lines")
