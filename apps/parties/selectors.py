"""Read-only queries for customers and suppliers.

As in the ledger app, every query filters by ``organization_id`` explicitly rather
than relying on the request context, so a selector can never be the thing that leaks
across tenants.
"""

from __future__ import annotations

import uuid

from django.db.models import Q

from apps.parties.models import Customer, Supplier

#: Maps the public party kind onto the model that owns it.
PARTY_MODELS = {"CUSTOMER": Customer, "SUPPLIER": Supplier}


def _as_uuid(value):
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


def get_party(model, organization_id, party_id):
    """Fetch one party of ``model`` in ``organization_id``, soft-deleted rows excluded."""
    # Each table carries only its own control account: a Customer is owed money, a
    # Supplier is owed *by* us, so the two do not share a related field.
    control_account = "receivable_account" if model is Customer else "payable_account"
    return (
        model.all_objects.filter(
            organization_id=_as_uuid(organization_id), deleted_at__isnull=True, pk=party_id
        )
        .select_related(control_account)
        .first()
    )


def get_customer(organization_id, customer_id) -> Customer | None:
    return get_party(Customer, organization_id, customer_id)


def get_supplier(organization_id, supplier_id) -> Supplier | None:
    return get_party(Supplier, organization_id, supplier_id)


def list_customers(
    organization_id,
    *,
    is_active: bool | None = None,
    state_code: str | None = None,
    search: str | None = None,
):
    return _filtered(Customer, organization_id, is_active, state_code, search)


def list_suppliers(
    organization_id,
    *,
    is_active: bool | None = None,
    state_code: str | None = None,
    search: str | None = None,
):
    return _filtered(Supplier, organization_id, is_active, state_code, search)


def _filtered(model, organization_id, is_active, state_code, search):
    queryset = model.all_objects.filter(
        organization_id=_as_uuid(organization_id), deleted_at__isnull=True
    )
    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)
    if state_code:
        queryset = queryset.filter(state_code=state_code)
    if search:
        queryset = queryset.filter(
            Q(name__icontains=search)
            | Q(legal_name__icontains=search)
            | Q(gstin__icontains=search)
            | Q(phone__icontains=search)
            | Q(email__icontains=search)
        )
    return queryset.order_by("name")
