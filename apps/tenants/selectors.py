"""Read-only queries for the tenants app."""

from __future__ import annotations

import uuid
from datetime import date

from apps.tenants.models import AccountingPeriod, FinancialYear, Organization


def get_organization(organization_id) -> Organization | None:
    return Organization.objects.filter(pk=organization_id).first()


def list_organizations_for_user(user) -> list[Organization]:
    """Every organization the user can reach, directly or through a CA workspace.

    A CA firm's accountant sees the firm workspace plus every client organization
    underneath it.
    """
    from apps.accounts_rbac.selectors import list_memberships_for_user

    organization_ids = {m.organization_id for m in list_memberships_for_user(user)}
    if not organization_ids:
        return []

    firms = list(
        Organization.objects.filter(pk__in=organization_ids, organization_type="CA_FIRM")
    )
    parents = {firm.pk for firm in firms}
    clients: list[Organization] = []
    if parents:
        clients = list(Organization.objects.filter(parent_id__in=parents))

    by_id = {org.pk: org for org in firms + clients}
    return sorted(by_id.values(), key=lambda org: (org.organization_type, org.name))


def get_financial_year_for_date(organization_id, on_date: date) -> FinancialYear | None:
    return (
        FinancialYear.all_objects.filter(
            organization_id=_as_uuid(organization_id),
            start_date__lte=on_date,
            end_date__gte=on_date,
        )
        .order_by("-start_date")
        .first()
    )


def get_period_for_date(organization_id, on_date: date) -> AccountingPeriod | None:
    """The single period covering ``on_date``.

    Returns at most one row: an exclusion constraint guarantees periods cannot
    overlap within an organization.
    """
    return (
        AccountingPeriod.all_objects.filter(
            organization_id=_as_uuid(organization_id),
            period_start__lte=on_date,
            period_end__gte=on_date,
        )
        .select_related("financial_year")
        .first()
    )


def list_periods(organization_id, *, financial_year_id=None) -> list[AccountingPeriod]:
    queryset = AccountingPeriod.all_objects.filter(
        organization_id=_as_uuid(organization_id)
    )
    if financial_year_id:
        queryset = queryset.filter(financial_year_id=financial_year_id)
    return list(queryset.order_by("period_start"))


def _as_uuid(value):
    if isinstance(value, uuid.UUID):
        return value
    return uuid.UUID(str(value))
