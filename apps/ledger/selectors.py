"""Read-only queries for the ledger app.

Every query filters by ``organization_id`` explicitly rather than relying on the
request context, so a selector can never be the thing that leaks across tenants.
"""

from __future__ import annotations

import uuid
from datetime import date

from django.db.models import Exists, OuterRef, Q

from apps.ledger.constants import EntryStatus
from apps.ledger.models import Account, JournalEntry


def _as_uuid(value):
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


# --- Accounts -------------------------------------------------------------------


def get_account(organization_id, account_id) -> Account | None:
    return (
        Account.all_objects.filter(
            organization_id=_as_uuid(organization_id),
            deleted_at__isnull=True,
            pk=account_id,
        )
        .select_related("parent")
        .first()
    )


def get_account_by_code(organization_id, code: str) -> Account | None:
    return (
        Account.all_objects.filter(
            organization_id=_as_uuid(organization_id),
            deleted_at__isnull=True,
            code=code,
        )
        .select_related("parent")
        .first()
    )


def get_account_by_system_key(organization_id, system_key: str) -> Account | None:
    """Locate one of the well-known accounts (AR, AP, SALES, GST_*, ROUND_OFF).

    Documents never post to a hard-coded account code; they resolve the account the
    organization actually holds the key on, so a renamed or recoded chart keeps working.
    """
    if not system_key:
        return None
    return (
        Account.all_objects.filter(
            organization_id=_as_uuid(organization_id),
            deleted_at__isnull=True,
            system_key=system_key,
        )
        .select_related("parent")
        .first()
    )


def list_accounts(
    organization_id,
    *,
    account_type: str | None = None,
    is_group: bool | None = None,
    is_active: bool | None = None,
    search: str | None = None,
):
    queryset = Account.all_objects.filter(
        organization_id=_as_uuid(organization_id), deleted_at__isnull=True
    )
    if account_type:
        queryset = queryset.filter(account_type=account_type)
    if is_group is not None:
        queryset = queryset.filter(is_group=is_group)
    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)
    if search:
        queryset = queryset.filter(Q(code__icontains=search) | Q(name__icontains=search))
    return queryset.select_related("parent").order_by("code")


# --- Journal entries ------------------------------------------------------------


def _with_reversal_flag(queryset):
    """Annotate ``is_reversed`` without an N+1 query."""
    return queryset.annotate(
        is_reversed=Exists(
            JournalEntry.all_objects.filter(reversal_of=OuterRef("pk"))
        )
    )


def get_journal_entry(organization_id, entry_id) -> JournalEntry | None:
    queryset = _with_reversal_flag(
        JournalEntry.all_objects.filter(
            organization_id=_as_uuid(organization_id), pk=entry_id
        )
    )
    return (
        queryset.select_related("posted_by", "created_by", "reversal_of")
        .prefetch_related("lines__account")
        .first()
    )


def list_journal_entries(
    organization_id,
    *,
    status: str | None = None,
    voucher_type: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    account_id=None,
    search: str | None = None,
):
    queryset = _with_reversal_flag(
        JournalEntry.all_objects.filter(organization_id=_as_uuid(organization_id))
    )
    if status:
        queryset = queryset.filter(status=status)
    if voucher_type:
        queryset = queryset.filter(voucher_type=voucher_type)
    if date_from:
        queryset = queryset.filter(entry_date__gte=date_from)
    if date_to:
        queryset = queryset.filter(entry_date__lte=date_to)
    if account_id:
        queryset = queryset.filter(lines__account_id=account_id).distinct()
    if search:
        queryset = queryset.filter(
            Q(entry_number__icontains=search)
            | Q(narration__icontains=search)
            | Q(reference__icontains=search)
        )
    return queryset.select_related("posted_by", "created_by").prefetch_related(
        "lines__account"
    )


def posted_entry_count(organization_id) -> int:
    return JournalEntry.all_objects.filter(
        organization_id=_as_uuid(organization_id), status=EntryStatus.POSTED
    ).count()
