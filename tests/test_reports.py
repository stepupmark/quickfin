"""Report tests, driven through the API because that is how the reports are consumed."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from apps.ledger.services import create_journal_entry
from tests.conftest import POSTING_DATE

TRIAL_BALANCE_URL = "/api/v1/reports/trial-balance/"
GENERAL_LEDGER_URL = "/api/v1/reports/general-ledger/"
PROFIT_LOSS_URL = "/api/v1/reports/profit-and-loss/"
BALANCE_SHEET_URL = "/api/v1/reports/balance-sheet/"


@pytest.fixture
def ledger_org(org_context, chart, cash, sales, rent, owner):
    """A sale of 1000 and a rent payment of 200, both posted."""
    create_journal_entry(
        organization=org_context,
        entry_date=POSTING_DATE,
        narration="Cash sale",
        lines=[
            {"account": cash.pk, "debit": "1000.0000"},
            {"account": sales.pk, "credit": "1000.0000"},
        ],
        actor=owner,
    )
    create_journal_entry(
        organization=org_context,
        entry_date=date(2025, 5, 10),
        narration="Rent",
        lines=[
            {"account": rent.pk, "debit": "200.0000"},
            {"account": cash.pk, "credit": "200.0000"},
        ],
        actor=owner,
    )
    return org_context


def test_trial_balance_totals_net_to_zero(api_client, auth, owner, ledger_org):
    response = api_client.get(
        TRIAL_BALANCE_URL, {"as_of": "2025-12-31"}, **auth(owner, ledger_org)
    )

    assert response.status_code == 200, response.content
    body = response.json()
    assert body["is_balanced"] is True
    assert Decimal(body["total_debit"]) == Decimal(body["total_credit"])


def test_trial_balance_shows_a_net_position_per_account(api_client, auth, owner, ledger_org):
    response = api_client.get(
        TRIAL_BALANCE_URL, {"as_of": "2025-12-31"}, **auth(owner, ledger_org)
    )
    lines = {line["code"]: line for line in response.json()["lines"]}

    assert Decimal(lines["1010"]["net_debit"]) == Decimal("800.0000")  # 1000 in, 200 out
    assert Decimal(lines["4010"]["net_credit"]) == Decimal("1000.0000")
    assert Decimal(lines["5030"]["net_debit"]) == Decimal("200.0000")


def test_trial_balance_respects_a_start_date(api_client, auth, owner, ledger_org):
    response = api_client.get(
        TRIAL_BALANCE_URL,
        {"start": "2025-05-01", "as_of": "2025-12-31"},
        **auth(owner, ledger_org),
    )
    codes = {line["code"] for line in response.json()["lines"]}

    # April's sale is excluded, so only the May rent remains.
    assert codes == {"1010", "5030"}


def test_general_ledger_computes_a_running_balance(api_client, auth, owner, ledger_org, chart):
    cash = chart["by_key"]["CASH"]

    response = api_client.get(
        GENERAL_LEDGER_URL, {"account_id": str(cash.pk)}, **auth(owner, ledger_org)
    )

    assert response.status_code == 200, response.content
    body = response.json()
    assert body["account"]["code"] == "1010"
    assert [Decimal(row["balance"]) for row in body["rows"]] == [
        Decimal("1000.0000"),
        Decimal("800.0000"),
    ]
    assert Decimal(body["closing_balance"]) == Decimal("800.0000")


def test_general_ledger_requires_an_account(api_client, auth, owner, ledger_org):
    response = api_client.get(GENERAL_LEDGER_URL, **auth(owner, ledger_org))

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_report_parameter"


def test_profit_and_loss_reports_income_less_expenses(api_client, auth, owner, ledger_org):
    response = api_client.get(
        PROFIT_LOSS_URL,
        {"start": "2025-04-01", "as_of": "2025-12-31"},
        **auth(owner, ledger_org),
    )

    assert response.status_code == 200, response.content
    body = response.json()
    assert Decimal(body["total_income"]) == Decimal("1000.0000")
    assert Decimal(body["total_expense"]) == Decimal("200.0000")
    assert Decimal(body["net_profit"]) == Decimal("800.0000")


def test_balance_sheet_balances_and_folds_in_current_earnings(api_client, auth, owner, ledger_org):
    response = api_client.get(
        BALANCE_SHEET_URL, {"as_of": "2025-12-31"}, **auth(owner, ledger_org)
    )

    assert response.status_code == 200, response.content
    body = response.json()
    assert body["is_balanced"] is True
    assert Decimal(body["total_assets"]) == Decimal("800.0000")
    assert Decimal(body["current_earnings"]) == Decimal("800.0000")
    assert Decimal(body["total_liabilities_and_equity"]) == Decimal("800.0000")


def test_drafts_are_invisible_to_reports(
    api_client, auth, owner, ledger_org, chart, cash, sales
):
    create_journal_entry(
        organization=ledger_org,
        entry_date=POSTING_DATE,
        narration="Unposted",
        lines=[
            {"account": cash.pk, "debit": "5000.0000"},
            {"account": sales.pk, "credit": "5000.0000"},
        ],
        post=False,
        actor=owner,
    )

    response = api_client.get(
        TRIAL_BALANCE_URL, {"as_of": "2025-12-31"}, **auth(owner, ledger_org)
    )

    assert Decimal(response.json()["total_debit"]) == Decimal("1000.0000")


def test_a_report_against_another_organization_is_refused(
    api_client, auth, owner, ledger_org, other_organization
):
    response = api_client.get(
        TRIAL_BALANCE_URL, {"as_of": "2025-12-31"}, **auth(owner, other_organization)
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "tenant_isolation_violation"
