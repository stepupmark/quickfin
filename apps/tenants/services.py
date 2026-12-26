"""Write operations for the tenants app: organization setup and period locking."""

from __future__ import annotations

from datetime import date, timedelta

from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from apps.core.audit import record_audit, snapshot
from apps.core.constants import AuditAction
from apps.core.exceptions import JournalEntryValidationError, PeriodLockedError
from apps.core.hooks import provision_organization
from apps.tenants.models import (
    BLOCKING_PERIOD_STATUSES,
    AccountingPeriod,
    FinancialYear,
    Organization,
    OrganizationSettings,
    PeriodStatus,
)
from apps.tenants.selectors import get_period_for_date


def create_organization(
    *,
    name: str,
    organization_type: str = "STANDALONE",
    owner=None,
    parent: Organization | None = None,
    **fields,
) -> Organization:
    """Create an organization and, when ``owner`` is given, grant them Super Admin."""
    with transaction.atomic():
        organization = Organization.objects.create(
            name=name,
            slug=_unique_slug(name),
            organization_type=organization_type,
            parent=parent,
            **fields,
        )
        OrganizationSettings.objects.create(organization=organization)
        if owner is not None:
            provision_organization(organization, owner, "SUPER_ADMIN")
        record_audit(
            action=AuditAction.CREATE,
            entity_type="tenants.organization",
            entity_id=organization.pk,
            organization_id=organization.pk,
            entity_label=organization.name,
            after=snapshot(organization),
        )
    return organization


def _unique_slug(name: str) -> str:
    base = slugify(name)[:60] or "organization"
    candidate = base
    suffix = 1
    while Organization.all_objects.filter(slug=candidate).exists():
        suffix += 1
        candidate = f"{base}-{suffix}"[:80]
    return candidate


@transaction.atomic
def create_financial_year(
    *,
    organization: Organization,
    name: str,
    start_date: date,
    end_date: date,
    generate_periods: bool = True,
) -> FinancialYear:
    """Create a financial year; by default its monthly periods are generated too.

    Periods must exist before anything can be posted: posting requires a covering
    period so the lock state is always knowable.
    """
    if start_date >= end_date:
        raise JournalEntryValidationError("Financial year start must precede its end.")

    financial_year = FinancialYear.objects.create(
        organization=organization,
        name=name,
        start_date=start_date,
        end_date=end_date,
    )
    if generate_periods:
        _generate_monthly_periods(financial_year)

    record_audit(
        action=AuditAction.CREATE,
        entity_type="tenants.financialyear",
        entity_id=financial_year.pk,
        organization_id=organization.pk,
        entity_label=financial_year.name,
        after=snapshot(financial_year),
    )
    return financial_year


def _generate_monthly_periods(financial_year: FinancialYear) -> list[AccountingPeriod]:
    periods = [
        AccountingPeriod(
            organization=financial_year.organization,
            financial_year=financial_year,
            name=period_start.strftime("%b %Y"),
            period_start=period_start,
            period_end=period_end,
            status=PeriodStatus.OPEN,
        )
        for period_start, period_end in _iter_months(
            financial_year.start_date, financial_year.end_date
        )
    ]
    return AccountingPeriod.all_objects.bulk_create(periods)


def _iter_months(start: date, end: date):
    """Yield ``(period_start, period_end)`` clipped to ``[start, end]``."""
    cursor = start.replace(day=1)
    while cursor <= end:
        next_month = (cursor.replace(day=28) + timedelta(days=4)).replace(day=1)
        yield max(cursor, start), min(next_month - timedelta(days=1), end)
        cursor = next_month


@transaction.atomic
def set_period_status(
    period: AccountingPeriod, *, status: str, actor=None
) -> AccountingPeriod:
    """Lock, unlock or close a period. Writes an audit row for every transition."""
    before = snapshot(period, fields=["status", "locked_at", "locked_by"])
    period.status = status
    if status in BLOCKING_PERIOD_STATUSES:
        period.locked_at = timezone.now()
        period.locked_by = actor
    else:
        period.locked_at = None
        period.locked_by = None
    period.save(update_fields=["status", "locked_at", "locked_by", "updated_at"])

    action = (
        AuditAction.LOCK_PERIOD
        if status in BLOCKING_PERIOD_STATUSES
        else AuditAction.UNLOCK_PERIOD
    )
    record_audit(
        action=action,
        entity_type="tenants.accountingperiod",
        entity_id=period.pk,
        organization_id=period.organization_id,
        entity_label=period.name,
        before=before,
        after=snapshot(period, fields=["status", "locked_at", "locked_by"]),
    )
    return period


def assert_period_open(organization_id, on_date: date) -> AccountingPeriod:
    """Fail unless ``on_date`` falls in a period that accepts postings.

    Raises:
        JournalEntryValidationError: no period covers the date.
        PeriodLockedError: the covering period is locked or closed.
    """
    period = get_period_for_date(organization_id, on_date)
    if period is None:
        raise JournalEntryValidationError(
            f"No accounting period covers {on_date.isoformat()}. "
            "Create the financial year before posting."
        )
    if not period.is_open_for_posting:
        raise PeriodLockedError(
            f"Accounting period '{period.name}' is {period.get_status_display().lower()}.",
            details={"period_id": str(period.pk), "status": period.status},
        )
    return period
