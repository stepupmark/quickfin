"""Service-layer tests for the double-entry engine.

These exercise the accounting rules directly, with no HTTP in the way. The tests
that need a *commit* to observe a database trigger live in
``test_ledger_constraints.py`` instead.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from apps.core.audit import AuditLog
from apps.core.exceptions import (
    InvalidEntryStateError,
    JournalEntryValidationError,
    PeriodLockedError,
    TenantIsolationError,
    UnbalancedJournalEntryError,
)
from apps.ledger.constants import EntryStatus
from apps.ledger.models import Account, JournalEntry, JournalLine
from apps.ledger.services import create_journal_entry, reverse_journal_entry
from apps.tenants.models import AccountingPeriod, PeriodStatus
from apps.tenants.services import set_period_status
from tests.conftest import POSTING_DATE


def _lines(debit_account, credit_account, amount="1000.0000"):
    return [
        {"account": debit_account.pk, "debit": amount, "description": "debit leg"},
        {"account": credit_account.pk, "credit": amount, "description": "credit leg"},
    ]


def _post(organization, debit_account, credit_account, *, actor=None, amount="1000.0000", entry_date=POSTING_DATE):
    return create_journal_entry(
        organization=organization,
        entry_date=entry_date,
        lines=_lines(debit_account, credit_account, amount),
        narration="Cash sale",
        actor=actor,
    )


# --- Balancing ------------------------------------------------------------------


def test_a_balanced_entry_is_created_and_posted(org_context, chart, cash, sales, owner):
    entry = _post(org_context, cash, sales, actor=owner)

    assert entry.status == EntryStatus.POSTED
    assert entry.entry_number == "JV-0001"
    assert entry.total_debit == Decimal("1000.0000")
    assert entry.total_credit == Decimal("1000.0000")
    assert entry.posted_at is not None
    assert entry.posting_date == POSTING_DATE
    assert entry.created_by_id == owner.pk

    lines = list(JournalLine.all_objects.filter(entry=entry).order_by("line_no"))
    assert [line.line_no for line in lines] == [1, 2]
    assert {line.account.code for line in lines} == {"1010", "4010"}


def test_debits_must_equal_credits(org_context, chart, cash, sales):
    with pytest.raises(UnbalancedJournalEntryError) as caught:
        create_journal_entry(
            organization=org_context,
            entry_date=POSTING_DATE,
            lines=[
                {"account": cash.pk, "debit": "1000.0000"},
                {"account": sales.pk, "credit": "900.0000"},
            ],
        )

    assert caught.value.details["difference"] == "100.0000"
    assert JournalEntry.all_objects.filter(organization=org_context).count() == 0


def test_an_entry_needs_at_least_two_lines(org_context, chart, cash):
    with pytest.raises(UnbalancedJournalEntryError, match="at least two lines"):
        create_journal_entry(
            organization=org_context,
            entry_date=POSTING_DATE,
            lines=[{"account": cash.pk, "debit": "100.0000"}],
        )


def test_a_line_cannot_be_double_sided(org_context, chart, cash, sales):
    with pytest.raises(JournalEntryValidationError, match="both a debit and a credit"):
        create_journal_entry(
            organization=org_context,
            entry_date=POSTING_DATE,
            lines=[
                {"account": cash.pk, "debit": "100.0000", "credit": "100.0000"},
                {"account": sales.pk, "credit": "100.0000"},
            ],
        )


def test_a_zero_valued_line_is_refused(org_context, chart, cash, sales):
    with pytest.raises(JournalEntryValidationError, match="must carry a debit or a credit"):
        create_journal_entry(
            organization=org_context,
            entry_date=POSTING_DATE,
            lines=[
                {"account": cash.pk, "debit": "100.0000"},
                {"account": sales.pk},
            ],
        )


# --- Account eligibility --------------------------------------------------------


def test_a_group_account_cannot_be_posted_to(org_context, chart, cash, sales):
    group = chart["by_code"]["4000"]  # "Revenue" is a heading, not a postable leaf

    with pytest.raises(JournalEntryValidationError, match="group heading"):
        create_journal_entry(
            organization=org_context,
            entry_date=POSTING_DATE,
            lines=[
                {"account": cash.pk, "debit": "100.0000"},
                {"account": group.pk, "credit": "100.0000"},
            ],
        )


def test_an_inactive_account_cannot_be_posted_to(org_context, chart, cash, sales):
    cash.is_active = False
    cash.save(update_fields=["is_active", "updated_at"])

    with pytest.raises(JournalEntryValidationError, match="inactive"):
        _post(org_context, cash, sales)


def test_an_account_from_another_organization_is_refused(org_context, other_organization, chart, cash, sales):
    foreign = Account.all_objects.create(
        organization=other_organization, code="9000", name="Globex Only", account_type="ASSET"
    )

    with pytest.raises(TenantIsolationError):
        create_journal_entry(
            organization=org_context,
            entry_date=POSTING_DATE,
            lines=[
                {"account": cash.pk, "debit": "10.0000"},
                {"account": foreign.pk, "credit": "10.0000"},
            ],
        )


# --- Immutability ---------------------------------------------------------------


def test_a_posted_entry_is_immutable_at_the_orm_level(org_context, chart, cash, sales, owner):
    entry = _post(org_context, cash, sales, actor=owner)
    entry.narration = "tampered"

    with pytest.raises(PermissionError, match="immutable"):
        entry.save()


def test_a_posted_entry_cannot_be_deleted(org_context, chart, cash, sales, owner):
    entry = _post(org_context, cash, sales, actor=owner)

    with pytest.raises(PermissionError, match="cannot be deleted"):
        entry.delete()

    assert JournalEntry.all_objects.filter(pk=entry.pk).exists()


def test_only_the_posting_transition_may_change_a_stored_draft(org_context, chart, cash, sales):
    draft = create_journal_entry(
        organization=org_context,
        entry_date=POSTING_DATE,
        lines=_lines(cash, sales),
        post=False,
    )

    # A draft is ordinary editable data.
    draft.narration = "edited draft"
    draft.save()
    draft.refresh_from_db()
    assert draft.narration == "edited draft"

    # Flipping status by hand - rather than through post_journal_entry - is refused.
    draft.status = EntryStatus.POSTED
    with pytest.raises(PermissionError, match="posting transition"):
        draft.save()


# --- Reversal -------------------------------------------------------------------


def test_reversing_an_entry_mirrors_it_and_leaves_the_original_intact(org_context, chart, cash, sales, owner):
    original = _post(org_context, cash, sales, actor=owner)

    reversal = reverse_journal_entry(original, actor=owner)

    assert reversal.status == EntryStatus.POSTED
    assert reversal.reversal_of_id == original.pk
    assert reversal.total_debit == original.total_credit
    assert reversal.total_credit == original.total_debit

    by_account = {
        line.account_id: (line.debit, line.credit)
        for line in JournalLine.all_objects.filter(entry=reversal)
    }
    assert by_account[cash.pk] == (Decimal("0.0000"), Decimal("1000.0000"))
    assert by_account[sales.pk] == (Decimal("1000.0000"), Decimal("0.0000"))

    original.refresh_from_db()
    assert original.status == EntryStatus.POSTED
    assert original.narration == "Cash sale"
    assert JournalLine.all_objects.filter(entry=original).count() == 2


def test_an_entry_cannot_be_reversed_twice(org_context, chart, cash, sales, owner):
    original = _post(org_context, cash, sales, actor=owner)
    reverse_journal_entry(original, actor=owner)

    with pytest.raises(InvalidEntryStateError, match="already been reversed"):
        reverse_journal_entry(original, actor=owner)


def test_only_a_posted_entry_can_be_reversed(org_context, chart, cash, sales, owner):
    draft = create_journal_entry(
        organization=org_context,
        entry_date=POSTING_DATE,
        lines=_lines(cash, sales),
        post=False,
    )

    with pytest.raises(InvalidEntryStateError, match="Only a posted entry"):
        reverse_journal_entry(draft, actor=owner)


# --- Period locking -------------------------------------------------------------


def test_posting_respects_a_locked_period(org_context, chart, cash, sales, owner):
    period = AccountingPeriod.all_objects.get(
        organization=org_context, period_start=date(2025, 4, 1)
    )
    set_period_status(period, status=PeriodStatus.LOCKED, actor=owner)

    with pytest.raises(PeriodLockedError):
        _post(org_context, cash, sales, actor=owner)


def test_posting_outside_any_period_is_refused(org_context, chart, cash, sales):
    with pytest.raises(JournalEntryValidationError, match="No accounting period"):
        _post(org_context, cash, sales, entry_date=date(2027, 6, 1))


def test_a_draft_may_be_created_outside_a_period(org_context, chart, cash, sales):
    draft = create_journal_entry(
        organization=org_context,
        entry_date=date(2027, 6, 1),
        lines=_lines(cash, sales),
        post=False,
    )

    assert draft.status == EntryStatus.DRAFT


def test_a_locked_period_blocks_reversals_too(org_context, chart, cash, sales, owner):
    original = _post(org_context, cash, sales, actor=owner)
    period = AccountingPeriod.all_objects.get(
        organization=org_context, period_start=date(2025, 4, 1)
    )
    set_period_status(period, status=PeriodStatus.CLOSED, actor=owner)

    with pytest.raises(PeriodLockedError):
        reverse_journal_entry(original, actor=owner)


# --- Audit trail ----------------------------------------------------------------


def test_posting_writes_an_audit_trail(org_context, chart, cash, sales, owner):
    entry = _post(org_context, cash, sales, actor=owner)

    actions = set(
        AuditLog.objects.filter(entity_id=str(entry.pk)).values_list("action", flat=True)
    )
    assert {"CREATE", "POST"} <= actions
