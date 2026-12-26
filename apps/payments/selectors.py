"""Read-only queries for payments and their allocations.

As elsewhere, every query filters by ``organization_id`` explicitly rather than relying
on the request context, so a selector can never be the thing that leaks across tenants.
"""

from __future__ import annotations

import uuid
from datetime import date

from django.db.models import Q

from apps.payments.models import Payment, PaymentAllocation


def _as_uuid(value):
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


def _base(model, organization_id):
    return model.all_objects.filter(organization_id=_as_uuid(organization_id))


def get_payment(organization_id, payment_id) -> Payment | None:
    return (
        _base(Payment, organization_id)
        .select_related("customer", "supplier", "bank_account", "journal_entry", "posted_by")
        .prefetch_related("allocations__invoice", "allocations__bill")
        .filter(pk=payment_id)
        .first()
    )


def list_payments(
    organization_id,
    *,
    payment_type: str | None = None,
    customer_id=None,
    supplier_id=None,
    status: str | None = None,
    mode: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    unallocated_only: bool = False,
    search: str | None = None,
):
    queryset = _base(Payment, organization_id)
    if payment_type:
        queryset = queryset.filter(payment_type=payment_type)
    if customer_id:
        queryset = queryset.filter(customer_id=customer_id)
    if supplier_id:
        queryset = queryset.filter(supplier_id=supplier_id)
    if status:
        queryset = queryset.filter(status=status)
    if mode:
        queryset = queryset.filter(mode=mode)
    if date_from:
        queryset = queryset.filter(payment_date__gte=date_from)
    if date_to:
        queryset = queryset.filter(payment_date__lte=date_to)
    if unallocated_only:
        queryset = queryset.filter(unallocated_amount__gt=0)
    if search:
        queryset = queryset.filter(
            Q(number__icontains=search)
            | Q(reference__icontains=search)
            | Q(instrument_no__icontains=search)
            | Q(customer__name__icontains=search)
            | Q(supplier__name__icontains=search)
        )
    return queryset.select_related("customer", "supplier", "bank_account")


def get_allocation(organization_id, allocation_id) -> PaymentAllocation | None:
    return (
        _base(PaymentAllocation, organization_id)
        .select_related("payment", "invoice", "bill")
        .filter(pk=allocation_id)
        .first()
    )


def list_allocations(payment):
    """Every allocation made against one payment, oldest first."""
    return (
        PaymentAllocation.all_objects.filter(payment=payment)
        .select_related("invoice", "bill")
        .order_by("created_at")
    )
