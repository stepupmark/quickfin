"""Purchase bills and debit notes: numbering, the mirror entry, and input tax credit."""

from __future__ import annotations

from decimal import Decimal

from apps.core.constants import DocumentStatus
from apps.ledger.constants import EntryStatus
from apps.purchasing.services import (
    create_debit_note,
    create_purchase_bill,
    post_debit_note,
    post_purchase_bill,
)
from tests.conftest import POSTING_DATE

BILLS_URL = "/api/v1/purchases/bills/"
TRIAL_BALANCE_URL = "/api/v1/reports/trial-balance/"


def _bill_lines(tax_rates):
    return [
        {
            "item_name": "Raw material",
            "quantity": "10",
            "unit_price": "100",
            "hsn_code": "8471",
            "tax_rate": tax_rates["GST 18%"].pk,
        }
    ]


def test_a_bill_takes_the_first_number_in_the_pi_series(
    organization, seller_state, chart, supplier, tax_rates
):
    bill = create_purchase_bill(
        organization=organization,
        supplier=supplier,
        document_date=POSTING_DATE,
        lines=_bill_lines(tax_rates),
    )
    posted = post_purchase_bill(bill)

    assert posted.number == "PI-0001"
    assert posted.status == DocumentStatus.POSTED


def test_a_bill_debits_purchases_and_input_tax_and_credits_payables(
    organization, seller_state, chart, supplier, tax_rates
):
    bill = create_purchase_bill(
        organization=organization,
        supplier=supplier,
        document_date=POSTING_DATE,
        lines=_bill_lines(tax_rates),
    )
    posted = post_purchase_bill(bill)

    # The supplier is in Karnataka and the seller in Maharashtra: inter-state, so IGST.
    assert posted.supply_type == "INTER_STATE"
    assert posted.igst_total == Decimal("180")
    assert posted.grand_total == Decimal("1180")

    entry = posted.journal_entry
    assert entry.status == EntryStatus.POSTED
    balances: dict[str, Decimal] = {}
    for line in entry.lines.select_related("account"):
        balances[line.account.code] = balances.get(line.account.code, Decimal("0")) + (
            line.debit - line.credit
        )

    assert balances[chart["by_key"]["PURCHASES"].code] == Decimal("1000.0000")
    assert balances[chart["by_key"]["GST_IGST_INPUT"].code] == Decimal("180.0000")
    assert balances[chart["by_key"]["AP"].code] == Decimal("-1180.0000")


def test_a_bill_moves_payables_by_its_grand_total(
    api_client, auth, owner, organization, seller_state, chart, supplier, tax_rates
):
    payable_code = chart["by_key"]["AP"].code
    bill = create_purchase_bill(
        organization=organization,
        supplier=supplier,
        document_date=POSTING_DATE,
        lines=_bill_lines(tax_rates),
    )
    posted = post_purchase_bill(bill)

    response = api_client.get(
        TRIAL_BALANCE_URL, {"as_of": "2026-03-31"}, **auth(owner, organization)
    )

    assert response.status_code == 200, response.content
    lines = {line["code"]: line for line in response.json()["lines"]}
    assert Decimal(lines[payable_code]["net_credit"]) == Decimal(posted.grand_total)


def test_a_debit_note_mirrors_the_bill(
    organization, seller_state, chart, supplier, tax_rates
):
    bill = create_purchase_bill(
        organization=organization,
        supplier=supplier,
        document_date=POSTING_DATE,
        lines=_bill_lines(tax_rates),
    )
    post_purchase_bill(bill)

    note = create_debit_note(
        organization=organization,
        supplier=supplier,
        against_bill=bill,
        document_date=POSTING_DATE,
        lines=[
            {
                "item_name": "Raw material",
                "quantity": "2",
                "unit_price": "100",
                "tax_rate": tax_rates["GST 18%"].pk,
            }
        ],
    )
    posted = post_debit_note(note)

    assert posted.number == "DN-0001"
    assert posted.status == DocumentStatus.POSTED

    balances: dict[str, Decimal] = {}
    for line in posted.journal_entry.lines.select_related("account"):
        balances[line.account.code] = balances.get(line.account.code, Decimal("0")) + (
            line.debit - line.credit
        )

    # Dr payables / Cr purchase returns and input tax.
    assert balances[chart["by_key"]["AP"].code] == Decimal("236.0000")
    assert balances[chart["by_key"]["PURCHASE_RETURNS"].code] == Decimal("-200.0000")
    assert balances[chart["by_key"]["GST_IGST_INPUT"].code] == Decimal("-36.0000")


def test_a_bill_is_created_and_posted_through_the_api(
    api_client, auth, owner, organization, seller_state, chart, supplier, tax_rates
):
    created = api_client.post(
        BILLS_URL,
        {
            "document_date": POSTING_DATE.isoformat(),
            "supplier": str(supplier.pk),
            "supplier_bill_no": "DL/2025/0042",
            "lines": [
                {
                    "item_name": "Raw material",
                    "quantity": "10",
                    "unit_price": "100",
                    "tax_rate": str(tax_rates["GST 18%"].pk),
                }
            ],
        },
        format="json",
        **auth(owner, organization),
    )
    assert created.status_code == 201, created.content
    assert created.json()["number"] == "PI-0001"
    assert created.json()["supplier_bill_no"] == "DL/2025/0042"

    posted = api_client.post(
        f"{BILLS_URL}{created.json()['id']}/post/", {}, format="json",
        **auth(owner, organization),
    )

    assert posted.status_code == 200, posted.content
    assert posted.json()["status"] == DocumentStatus.POSTED
