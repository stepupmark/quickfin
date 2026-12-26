"""Database-level invariant tests.

The balance checks are *deferrable* constraint triggers, so they only fire when a
transaction actually commits. That is precisely why these tests use
``TransactionTestCase``: inside ``TestCase`` nothing ever commits, so the trigger
would never run and the test would pass for the wrong reason.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TransactionTestCase

from apps.accounts_rbac.models import User
from apps.core.context import clear_request_context
from apps.ledger.constants import EntryStatus
from apps.ledger.models import Account, JournalEntry, JournalLine
from apps.ledger.services import create_journal_entry, seed_chart_of_accounts
from apps.tenants.models import AccountingPeriod
from apps.tenants.services import create_financial_year, create_organization
from tests.conftest import FY_END, FY_START, PASSWORD, POSTING_DATE


class LedgerDatabaseFixture(TransactionTestCase):
    """An organization with a financial year, a chart of accounts and no service layer."""

    def setUp(self):
        super().setUp()
        clear_request_context()
        self.user = User.objects.create_user(
            email="db@acme.test", password=PASSWORD, full_name="Db Tester"
        )
        self.organization = create_organization(name="Trigger Co", owner=self.user)
        create_financial_year(
            organization=self.organization,
            name="FY 2025-26",
            start_date=FY_START,
            end_date=FY_END,
        )
        seed_chart_of_accounts(self.organization)
        self.cash = Account.all_objects.get(organization=self.organization, code="1010")
        self.sales = Account.all_objects.get(organization=self.organization, code="4010")

    def _posted_entry(self):
        return create_journal_entry(
            organization=self.organization,
            entry_date=POSTING_DATE,
            lines=[
                {"account": self.cash.pk, "debit": "500.0000"},
                {"account": self.sales.pk, "credit": "500.0000"},
            ],
        )

    def _raw_unbalanced_entry(self, *, debit: str, credit: str):
        """Write an entry straight to the ORM, bypassing every service-layer check."""
        entry = JournalEntry.objects.create(
            organization=self.organization,
            entry_number=f"RAW-{JournalEntry.all_objects.count() + 1}",
            entry_date=POSTING_DATE,
            status=EntryStatus.DRAFT,
            total_debit=Decimal(debit),
            total_credit=Decimal(credit),
        )
        JournalLine.objects.create(
            organization=self.organization,
            entry=entry,
            line_no=1,
            account=self.cash,
            debit=Decimal(debit),
        )
        JournalLine.objects.create(
            organization=self.organization,
            entry=entry,
            line_no=2,
            account=self.sales,
            credit=Decimal(credit),
        )
        return entry


class DeferredBalanceTriggerTests(LedgerDatabaseFixture):
    def test_an_unbalanced_entry_cannot_be_committed(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                entry = self._raw_unbalanced_entry(debit="100.0000", credit="90.0000")
                JournalEntry.objects.filter(pk=entry.pk).update(status=EntryStatus.POSTED)

        self.assertFalse(
            JournalEntry.all_objects.filter(status=EntryStatus.POSTED).exists()
        )

    def test_a_posted_entry_needs_at_least_two_lines(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                entry = JournalEntry.objects.create(
                    organization=self.organization,
                    entry_number="RAW-SINGLE",
                    entry_date=POSTING_DATE,
                    status=EntryStatus.DRAFT,
                    total_debit=Decimal("10.0000"),
                    total_credit=Decimal("10.0000"),
                )
                JournalLine.objects.create(
                    organization=self.organization,
                    entry=entry,
                    line_no=1,
                    account=self.cash,
                    debit=Decimal("10.0000"),
                )
                JournalEntry.objects.filter(pk=entry.pk).update(status=EntryStatus.POSTED)

    def test_a_balanced_entry_commits_cleanly(self):
        entry = self._posted_entry()
        self.assertTrue(JournalEntry.all_objects.filter(pk=entry.pk, status=EntryStatus.POSTED).exists())


class PostedImmutabilityTriggerTests(LedgerDatabaseFixture):
    def test_a_posted_entry_cannot_be_updated_in_the_database(self):
        entry = self._posted_entry()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                JournalEntry.objects.filter(pk=entry.pk).update(narration="tampered")

    def test_a_posted_entry_cannot_be_deleted_in_the_database(self):
        entry = self._posted_entry()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                JournalEntry.objects.filter(pk=entry.pk).delete()

    def test_the_lines_of_a_posted_entry_cannot_be_changed(self):
        entry = self._posted_entry()
        line = JournalLine.objects.filter(entry=entry).order_by("line_no").first()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                JournalLine.objects.filter(pk=line.pk).update(debit=Decimal("1.0000"))


class PeriodExclusionConstraintTests(TransactionTestCase):
    def test_overlapping_periods_are_rejected_for_the_same_organization(self):
        clear_request_context()
        user = User.objects.create_user(
            email="overlap@acme.test", password=PASSWORD, full_name="Overlap Tester"
        )
        organization = create_organization(name="Overlap Co", owner=user)
        financial_year = create_financial_year(
            organization=organization,
            name="FY 2025-26",
            start_date=FY_START,
            end_date=FY_END,
        )

        # April already exists; a range that straddles it in either direction must fail.
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                AccountingPeriod.objects.create(
                    organization=organization,
                    financial_year=financial_year,
                    name="Straddling April",
                    period_start=date(2025, 3, 25),
                    period_end=date(2025, 4, 10),
                )
