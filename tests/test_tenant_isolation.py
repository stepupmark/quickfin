"""Tenant isolation: the property that stops one organization reading another's books."""

from __future__ import annotations

import pytest

from apps.core.exceptions import JournalEntryValidationError, TenantIsolationError
from apps.ledger.models import Account
from apps.ledger.selectors import list_journal_entries
from apps.ledger.services import create_account, create_journal_entry, update_account
from tests.conftest import POSTING_DATE


def test_the_default_manager_scopes_queries_to_the_active_organization(
    org_context, other_organization, chart
):
    Account.all_objects.create(
        organization=other_organization, code="9000", name="Globex Only", account_type="ASSET"
    )

    # The context is pinned to Acme, so Globex's account is simply not there.
    assert Account.objects.filter(code="9000").count() == 0
    assert Account.objects.count() == len(chart["all"])


def test_a_selector_returns_nothing_for_another_organization(
    org_context, other_organization, chart, cash, sales
):
    create_journal_entry(
        organization=org_context,
        entry_date=POSTING_DATE,
        lines=[
            {"account": cash.pk, "debit": "100.0000"},
            {"account": sales.pk, "credit": "100.0000"},
        ],
    )

    assert list_journal_entries(org_context.pk).count() == 1
    assert list_journal_entries(other_organization.pk).count() == 0


def test_a_parent_account_from_another_organization_is_refused(
    org_context, other_organization, chart
):
    foreign_parent = Account.all_objects.create(
        organization=other_organization,
        code="9001",
        name="Foreign Heading",
        account_type="ASSET",
        is_group=True,
    )

    with pytest.raises(TenantIsolationError):
        create_account(
            organization=org_context,
            code="9002",
            name="Child Of Foreign",
            account_type="ASSET",
            parent=foreign_parent,
        )


def test_duplicate_account_codes_are_refused_within_an_organization(org_context, chart):
    with pytest.raises(JournalEntryValidationError, match="already exists"):
        create_account(
            organization=org_context, code="1010", name="Duplicate Cash", account_type="ASSET"
        )


def test_an_accounts_parent_can_be_explicitly_cleared(org_context, chart):
    account = chart["by_code"]["1010"]
    assert account.parent_id is not None

    updated = update_account(account, parent=None)

    assert updated.parent_id is None


def test_updating_an_account_without_a_parent_leaves_it_alone(org_context, chart):
    account = chart["by_code"]["1010"]
    original_parent_id = account.parent_id

    updated = update_account(account, name="Petty Cash")

    assert updated.parent_id == original_parent_id
    assert updated.name == "Petty Cash"


def test_an_account_cannot_be_its_own_ancestor(org_context, chart):
    parent = chart["by_code"]["1000"]
    child = chart["by_code"]["1020"]

    with pytest.raises(JournalEntryValidationError, match="cycle"):
        update_account(parent, parent=child)
