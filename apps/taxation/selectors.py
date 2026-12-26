"""Read-only queries for the GST masters."""

from __future__ import annotations

import uuid
from datetime import date

from django.db.models import Q

from apps.taxation.models import HSNCode, TaxRate


def _as_uuid(value):
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


def get_tax_rate(organization_id, rate_id) -> TaxRate | None:
    return TaxRate.all_objects.filter(
        organization_id=_as_uuid(organization_id), deleted_at__isnull=True, pk=rate_id
    ).first()


def list_tax_rates(
    organization_id, *, is_active: bool | None = None, search: str | None = None
):
    queryset = TaxRate.all_objects.filter(
        organization_id=_as_uuid(organization_id), deleted_at__isnull=True
    )
    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)
    if search:
        queryset = queryset.filter(name__icontains=search)
    return queryset.order_by("total_rate", "name")


def effective_tax_rate(
    organization_id, *, total_rate=None, name: str | None = None, on_date: date | None = None
) -> TaxRate | None:
    """The live rate matching a slab (by name or by percentage) on ``on_date``."""
    queryset = TaxRate.all_objects.filter(
        organization_id=_as_uuid(organization_id),
        deleted_at__isnull=True,
        is_active=True,
    )
    if name:
        queryset = queryset.filter(name=name)
    if total_rate is not None:
        queryset = queryset.filter(total_rate=total_rate)
    for rate in queryset.order_by("-effective_from"):
        if rate.covers(on_date):
            return rate
    return None


def get_hsn_code(organization_id, hsn_id) -> HSNCode | None:
    return (
        HSNCode.all_objects.filter(
            organization_id=_as_uuid(organization_id), deleted_at__isnull=True, pk=hsn_id
        )
        .select_related("default_tax_rate")
        .first()
    )


def find_hsn_code(organization_id, code: str) -> HSNCode | None:
    return (
        HSNCode.all_objects.filter(
            organization_id=_as_uuid(organization_id),
            deleted_at__isnull=True,
            code=str(code).strip(),
        )
        .select_related("default_tax_rate")
        .first()
    )


def list_hsn_codes(
    organization_id,
    *,
    code_type: str | None = None,
    is_active: bool | None = None,
    search: str | None = None,
):
    queryset = HSNCode.all_objects.filter(
        organization_id=_as_uuid(organization_id), deleted_at__isnull=True
    )
    if code_type:
        queryset = queryset.filter(code_type=code_type)
    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)
    if search:
        queryset = queryset.filter(Q(code__icontains=search) | Q(description__icontains=search))
    return queryset.select_related("default_tax_rate").order_by("code")
