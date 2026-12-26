"""Write operations for the ledger: chart of accounts and the posting engine.

The posting engine is the heart of the platform. It never trusts the caller: every
line is re-resolved against the organization, re-quantised to ``Decimal(19, 4)`` and
re-balanced before anything is written, and posting re-checks the balance inside the
same transaction that flips the entry to ``POSTED``.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Iterable

from django.db import transaction
from django.db.models import Count, Sum
from django.utils import timezone

from apps.core.audit import record_audit, snapshot
from apps.core.constants import AuditAction
from apps.core.decimal_utils import ZERO, as_money
from apps.core.exceptions import (
    InvalidEntryStateError,
    JournalEntryValidationError,
    MissingAccountError,
    TenantIsolationError,
    UnbalancedJournalEntryError,
)
from apps.ledger.coa_defaults import DEFAULT_COA
from apps.ledger.constants import (
    DOCUMENT_SERIES_PREFIXES,
    VOUCHER_PREFIXES,
    AccountType,
    EntryStatus,
    VoucherType,
)
from apps.ledger.models import Account, JournalEntry, JournalLine, NumberSeries
from apps.ledger.selectors import get_account_by_system_key
from apps.tenants.services import assert_period_open

#: Distinguishes "field not supplied" from an explicit ``None`` in update helpers.
_UNSET: Any = object()

# --- Chart of accounts ----------------------------------------------------------


@transaction.atomic
def seed_chart_of_accounts(
    organization, *, accounts: Iterable[dict[str, Any]] | None = None, actor=None
) -> list[Account]:
    """Create the default chart of accounts for ``organization``.

    Idempotent: accounts whose code already exists are skipped, so it is safe to
    call on an organization that was seeded (or hand-edited) before.
    """
    specs = list(accounts if accounts is not None else DEFAULT_COA)
    existing: dict[str, Account] = {
        account.code: account
        for account in Account.all_objects.filter(organization=organization)
    }

    created: list[Account] = []
    for spec in _parents_first(specs):
        code = spec["code"]
        if code in existing:
            continue
        parent = existing.get(spec.get("parent") or "")
        account = Account.objects.create(
            organization=organization,
            code=code,
            name=spec["name"],
            account_type=spec["type"],
            parent=parent,
            is_group=spec.get("is_group", False),
            system_key=spec.get("system_key", ""),
            description=spec.get("description", ""),
        )
        existing[code] = account
        created.append(account)

    if created:
        record_audit(
            action=AuditAction.CREATE,
            entity_type="ledger.account",
            entity_id=organization.pk,
            organization_id=organization.pk,
            entity_label=f"Chart of accounts ({len(created)} accounts)",
            after={"created_codes": [account.code for account in created]},
        )
    return created


def _parents_first(specs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Order specs so a parent is always created before its children."""
    by_code = {spec["code"]: spec for spec in specs}
    ordered: list[dict[str, Any]] = []
    seen: set[str] = set()

    def visit(spec: dict[str, Any]) -> None:
        code = spec["code"]
        if code in seen:
            return
        parent_code = spec.get("parent")
        if parent_code and parent_code in by_code:
            visit(by_code[parent_code])
        seen.add(code)
        ordered.append(spec)

    for spec in specs:
        visit(spec)
    return ordered


@transaction.atomic
def create_account(
    *,
    organization,
    code: str,
    name: str,
    account_type: str,
    parent: Account | None = None,
    is_group: bool = False,
    system_key: str = "",
    description: str = "",
    currency: str = "",
    actor=None,
) -> Account:
    """Create a single account, validating type and hierarchy."""
    code = (code or "").strip()
    if account_type not in AccountType.values:
        raise JournalEntryValidationError(
            f"Unknown account type '{account_type}'.", details={"valid_types": list(AccountType.values)}
        )
    if not code:
        raise JournalEntryValidationError("An account code is required.")
    if Account.all_objects.filter(organization=organization, code=code).exists():
        raise JournalEntryValidationError(
            f"Account code '{code}' already exists in this organization.",
            details={"code": code},
        )
    _assert_valid_parent(organization, parent, account_type)

    account = Account.objects.create(
        organization=organization,
        code=code,
        name=name,
        account_type=account_type,
        parent=parent,
        is_group=is_group,
        system_key=(system_key or "").strip(),
        description=description or "",
        currency=currency or "",
    )
    record_audit(
        action=AuditAction.CREATE,
        entity_type="ledger.account",
        entity_id=account.pk,
        organization_id=organization.pk,
        entity_label=str(account),
        after=snapshot(account),
    )
    return account


@transaction.atomic
def update_account(
    account: Account,
    *,
    name: str | None = None,
    description: str | None = None,
    is_active: bool | None = None,
    is_group: bool | None = None,
    system_key: str | None = None,
    parent: Account | None = _UNSET,
    actor=None,
) -> Account:
    """Update the mutable attributes of an account.

    ``code`` and ``account_type`` are deliberately immutable: reports and integrated
    systems key off them.
    """
    before = snapshot(account)
    if parent is not _UNSET:
        _assert_valid_parent(
            account.organization, parent, account.account_type, current=account
        )
        account.parent = parent
    if name is not None:
        account.name = name
    if description is not None:
        account.description = description
    if is_active is not None:
        account.is_active = is_active
    if is_group is not None:
        account.is_group = is_group
    if system_key is not None:
        account.system_key = system_key.strip()

    account.save()
    record_audit(
        action=AuditAction.UPDATE,
        entity_type="ledger.account",
        entity_id=account.pk,
        organization_id=account.organization_id,
        entity_label=str(account),
        before=before,
        after=snapshot(account),
    )
    return account


@transaction.atomic
def deactivate_account(account: Account, *, actor=None) -> Account:
    """Soft-delete an account. Posted history keeps referencing it."""
    before = snapshot(account, ["is_active", "deleted_at"])
    account.is_active = False
    account.save(update_fields=["is_active", "updated_at"])
    account.delete()
    record_audit(
        action=AuditAction.DELETE,
        entity_type="ledger.account",
        entity_id=account.pk,
        organization_id=account.organization_id,
        entity_label=str(account),
        before=before,
    )
    return account


def _assert_valid_parent(
    organization, parent: Account | None, account_type: str, current: Account | None = None
) -> None:
    if parent is None:
        return
    if str(parent.organization_id) != str(organization.pk):
        raise TenantIsolationError("The parent account belongs to another organization.")
    if current is not None and parent.pk == current.pk:
        raise JournalEntryValidationError("An account cannot be its own parent.")
    if parent.account_type != account_type:
        raise JournalEntryValidationError(
            "An account must have the same type as its parent.",
            details={"parent_type": parent.account_type, "account_type": account_type},
        )
    if current is not None:
        ancestor = parent
        while ancestor is not None:
            if ancestor.pk == current.pk:
                raise JournalEntryValidationError(
                    "That parent would create a cycle in the account tree."
                )
            ancestor = ancestor.parent


# --- Journal entries ------------------------------------------------------------


@transaction.atomic
def create_journal_entry(
    *,
    organization,
    entry_date: date,
    lines: list[dict[str, Any]],
    voucher_type: str = VoucherType.JOURNAL,
    narration: str = "",
    reference: str = "",
    post: bool = True,
    posting_date: date | None = None,
    entry_number: str | None = None,
    actor=None,
) -> JournalEntry:
    """Create (and by default post) a balanced journal entry.

    The entry is always written as a draft first and flipped to posted afterwards,
    which is what lets the database's posted-immutability trigger stay strict.

    ``entry_number`` lets an owning document (an invoice, bill or receipt) supply the
    number it already allocated, so the document and its voucher share one number
    instead of consuming two from two different series.
    """
    prepared, total_debit, total_credit = _normalise_lines(organization, lines)
    if post:
        assert_period_open(organization.pk, entry_date)

    entry = JournalEntry.objects.create(
        organization=organization,
        entry_number=entry_number or _allocate_entry_number(organization, voucher_type),
        entry_date=entry_date,
        voucher_type=voucher_type,
        status=EntryStatus.DRAFT,
        narration=narration or "",
        reference=reference or "",
        currency=organization.base_currency,
        total_debit=total_debit,
        total_credit=total_credit,
        created_by=actor,
    )
    _write_lines(organization, entry, prepared)
    record_audit(
        action=AuditAction.CREATE,
        entity_type="ledger.journalentry",
        entity_id=entry.pk,
        organization_id=organization.pk,
        entity_label=entry.entry_number,
        after=snapshot(
            entry,
            ["entry_number", "entry_date", "voucher_type", "status", "total_debit", "total_credit"],
        ),
    )
    if post:
        return post_journal_entry(entry, actor=actor, posting_date=posting_date)
    return entry


@transaction.atomic
def post_journal_entry(
    entry: JournalEntry, *, actor=None, posting_date: date | None = None
) -> JournalEntry:
    """Post a draft entry, locking it forever.

    The row is re-read under ``SELECT ... FOR UPDATE`` so two concurrent post
    attempts cannot both succeed, and the balance is re-verified against the
    persisted lines rather than the caller's payload.
    """
    locked = (
        JournalEntry.all_objects.select_for_update().filter(pk=entry.pk).first()
    )
    if locked is None:
        raise JournalEntryValidationError("The journal entry no longer exists.")
    if locked.status == EntryStatus.POSTED:
        raise InvalidEntryStateError(
            "This journal entry is already posted.", details={"entry_id": str(locked.pk)}
        )
    if locked.status != EntryStatus.DRAFT:
        raise InvalidEntryStateError(
            f"A {locked.status.lower()} entry cannot be posted.",
            details={"status": locked.status},
        )

    assert_period_open(locked.organization_id, locked.entry_date)
    _assert_balanced(locked)

    locked.status = EntryStatus.POSTED
    locked.posted_at = timezone.now()
    locked.posted_by = actor
    locked.posting_date = posting_date or locked.entry_date
    locked.save(
        update_fields=["status", "posted_at", "posted_by", "posting_date", "updated_at"]
    )
    record_audit(
        action=AuditAction.POST,
        entity_type="ledger.journalentry",
        entity_id=locked.pk,
        organization_id=locked.organization_id,
        entity_label=locked.entry_number,
        after=snapshot(locked, ["status", "posted_at", "posting_date"]),
    )
    return locked


@transaction.atomic
def reverse_journal_entry(
    entry: JournalEntry,
    *,
    reversal_date: date | None = None,
    narration: str = "",
    actor=None,
) -> JournalEntry:
    """Reverse a posted entry by posting its mirror image.

    Nothing on the original is mutated - the reversal links back through
    ``reversal_of``, so the audit trail and the frozen ledger both stay intact.
    """
    original = JournalEntry.all_objects.select_for_update().filter(pk=entry.pk).first()
    if original is None:
        raise JournalEntryValidationError("The journal entry no longer exists.")
    if original.status != EntryStatus.POSTED:
        raise InvalidEntryStateError(
            "Only a posted entry can be reversed.", details={"status": original.status}
        )
    if original.reversal_of_id is not None:
        raise InvalidEntryStateError("A reversal entry cannot itself be reversed.")
    if JournalEntry.all_objects.filter(reversal_of=original).exists():
        raise InvalidEntryStateError(
            "This entry has already been reversed.",
            details={"entry_id": str(original.pk)},
        )

    on_date = reversal_date or original.entry_date
    assert_period_open(original.organization_id, on_date)

    prepared = [
        {
            "account": line.account,
            "debit": line.credit,
            "credit": line.debit,
            "description": f"Reversal: {line.description}".strip()[:255],
        }
        for line in JournalLine.all_objects.filter(entry=original).select_related("account")
    ]

    reversal = JournalEntry.objects.create(
        organization=original.organization,
        entry_number=_allocate_entry_number(original.organization, original.voucher_type),
        entry_date=on_date,
        voucher_type=original.voucher_type,
        status=EntryStatus.DRAFT,
        narration=narration or f"Reversal of {original.entry_number}",
        reference=original.entry_number,
        currency=original.currency,
        total_debit=original.total_credit,
        total_credit=original.total_debit,
        created_by=actor,
        reversal_of=original,
    )
    _write_lines(original.organization, reversal, prepared)
    record_audit(
        action=AuditAction.REVERSE,
        entity_type="ledger.journalentry",
        entity_id=reversal.pk,
        organization_id=original.organization_id,
        entity_label=reversal.entry_number,
        after={"reversal_of": original.entry_number},
    )
    return post_journal_entry(reversal, actor=actor, posting_date=on_date)


# --- Internals ------------------------------------------------------------------


def _normalise_lines(organization, lines: list[dict[str, Any]]):
    """Validate and quantise the incoming lines; returns (lines, dr_total, cr_total)."""
    if not lines or len(lines) < 2:
        raise UnbalancedJournalEntryError(
            "A journal entry needs at least two lines.",
            details={"line_count": len(lines) if lines else 0},
        )

    prepared: list[dict[str, Any]] = []
    total_debit = ZERO
    total_credit = ZERO

    for index, raw in enumerate(lines, start=1):
        account = _resolve_account(organization, raw.get("account"))
        if account.is_group:
            raise JournalEntryValidationError(
                f"Account {account.code} is a group heading and cannot be posted to.",
                details={"line": index, "account": str(account.pk)},
            )
        if not account.is_active:
            raise JournalEntryValidationError(
                f"Account {account.code} is inactive.",
                details={"line": index, "account": str(account.pk)},
            )

        debit = as_money(raw.get("debit") or ZERO)
        credit = as_money(raw.get("credit") or ZERO)
        if debit < 0 or credit < 0:
            raise JournalEntryValidationError(
                "Debit and credit amounts cannot be negative.", details={"line": index}
            )
        if debit > 0 and credit > 0:
            raise JournalEntryValidationError(
                "A line cannot carry both a debit and a credit.",
                details={"line": index},
            )
        if debit == 0 and credit == 0:
            raise JournalEntryValidationError(
                "A line must carry a debit or a credit.", details={"line": index}
            )

        total_debit += debit
        total_credit += credit
        prepared.append(
            {
                "account": account,
                "debit": debit,
                "credit": credit,
                "description": (raw.get("description") or "")[:255],
            }
        )

    if total_debit != total_credit:
        raise UnbalancedJournalEntryError(
            f"Debits ({total_debit}) do not equal credits ({total_credit}).",
            details={
                "total_debit": str(total_debit),
                "total_credit": str(total_credit),
                "difference": str(total_debit - total_credit),
            },
        )
    return prepared, total_debit, total_credit


def _resolve_account(organization, reference) -> Account:
    if isinstance(reference, Account):
        account = reference
    else:
        account = Account.all_objects.filter(pk=reference, deleted_at__isnull=True).first()
    if account is None:
        raise JournalEntryValidationError(
            "One of the accounts does not exist.", details={"account": str(reference)}
        )
    if str(account.organization_id) != str(organization.pk):
        raise TenantIsolationError(
            "An account belongs to a different organization.",
            details={"account": str(account.pk)},
        )
    return account


def _write_lines(organization, entry: JournalEntry, prepared: list[dict[str, Any]]) -> None:
    JournalLine.objects.bulk_create(
        [
            JournalLine(
                organization=organization,
                entry=entry,
                line_no=index,
                account=item["account"],
                debit=item["debit"],
                credit=item["credit"],
                description=item["description"],
            )
            for index, item in enumerate(prepared, start=1)
        ]
    )


def _assert_balanced(entry: JournalEntry) -> None:
    """Re-check the persisted lines of ``entry`` sum to zero with at least two rows."""
    aggregates = JournalLine.all_objects.filter(entry=entry).aggregate(
        line_count=Count("id"),
        total_debit=Sum("debit"),
        total_credit=Sum("credit"),
    )
    line_count = aggregates["line_count"] or 0
    total_debit = aggregates["total_debit"] or ZERO
    total_credit = aggregates["total_credit"] or ZERO
    if line_count < 2:
        raise UnbalancedJournalEntryError(
            "A journal entry needs at least two lines.",
            details={"line_count": line_count},
        )
    if total_debit != total_credit:
        raise UnbalancedJournalEntryError(
            f"Debits ({total_debit}) do not equal credits ({total_credit}).",
            details={
                "entry_id": str(entry.pk),
                "total_debit": str(total_debit),
                "total_credit": str(total_credit),
            },
        )


def allocate_document_number(
    organization,
    series_code: str,
    *,
    prefix: str | None = None,
    name: str | None = None,
) -> str:
    """Reserve the next document number from ``series_code`` under a row lock.

    Public entry point for owning documents (invoices, bills, receipts) that need a
    human-readable number of their own. Must be called inside a transaction for the
    lock to serialise concurrent allocations.
    """
    series, _ = NumberSeries.all_objects.get_or_create(
        organization=organization,
        code=series_code,
        defaults={
            "name": name or dict(VoucherType.choices).get(series_code, series_code),
            "prefix": prefix
            or DOCUMENT_SERIES_PREFIXES.get(
                series_code, series_code[:2].upper()
            ),
        },
    )
    series = NumberSeries.all_objects.select_for_update().get(pk=series.pk)
    number = series.format(series.next_number)
    series.next_number = series.next_number + 1
    series.save(update_fields=["next_number", "updated_at"])
    return number


def _allocate_entry_number(organization, voucher_type: str) -> str:
    """Reserve the next document number for ``voucher_type`` under a row lock."""
    return allocate_document_number(
        organization,
        voucher_type,
        prefix=VOUCHER_PREFIXES.get(voucher_type, voucher_type[:2].upper()),
    )


def require_system_account(organization, system_key: str) -> Account:
    """Return the postable account holding ``system_key``, or fail loudly.

    Business documents (invoices, bills, receipts) locate the accounts they post to by
    ``system_key`` rather than by code, so an organization that recodes or renames its
    chart keeps working. A missing or non-postable account is a setup error, and it is
    better to say so plainly than to post to the wrong place.
    """
    account = get_account_by_system_key(organization.pk, system_key)
    if account is None:
        raise MissingAccountError(
            f"No account is configured for '{system_key}' in this organization.",
            details={"system_key": system_key},
        )
    if not account.is_postable or not account.is_active:
        raise MissingAccountError(
            f"Account {account.code} '{account.name}' cannot be posted to.",
            details={"system_key": system_key, "account_id": str(account.pk)},
        )
    return account
