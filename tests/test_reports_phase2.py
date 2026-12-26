"""Phase 2 reports: the registers, the aging buckets and the party statement.

Each test drives a report through the API and checks it against the documents that
produced it, because a report is only worth having if it agrees with the books.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from apps.payments.services import allocate, create_payment, post_payment
from apps.purchasing.services import create_purchase_bill, post_purchase_bill
from apps.sales.services import create_sales_invoice, post_sales_invoice
from tests.conftest import POSTING_DATE

SALES_REGISTER_URL = "/api/v1/reports/sales-register/"
PURCHASE_REGISTER_URL = "/api/v1/reports/purchase-register/"
RECEIVABLES_AGING_URL = "/api/v1/reports/receivables-aging/"
PAYABLES_AGING_URL = "/api/v1/reports/payables-aging/"
PARTY_STATEMENT_URL = "/api/v1/reports/party-statement/"
TRIAL_BALANCE_URL = "/api/v1/reports/trial-balance/"

FY_PERIOD = {"start": "2025-04-01", "end": "2026-03-31"}
#: After the invoice's due date (2025-04-30), so it ages into the oldest bucket.
LATE = {"as_of": "2026-03-31"}


def _post_invoice(organization, customer, tax_rates, *, quantity="10", unit_price="100"):
    invoice = create_sales_invoice(
        organization=organization,
        customer=customer,
        document_date=POSTING_DATE,
        lines=[
            {
                "item_name": "Widget",
                "quantity": quantity,
                "unit_price": unit_price,
                "hsn_code": "8471",
                "tax_rate": tax_rates["GST 18%"].pk,
            }
        ],
    )
    return post_sales_invoice(invoice)


def _post_bill(organization, supplier, tax_rates):
    bill = create_purchase_bill(
        organization=organization,
        supplier=supplier,
        document_date=POSTING_DATE,
        lines=[
            {
                "item_name": "Raw material",
                "quantity": "10",
                "unit_price": "100",
                "tax_rate": tax_rates["GST 18%"].pk,
            }
        ],
    )
    return post_purchase_bill(bill)


# --- Registers -------------------------------------------------------------------


def test_sales_register_totals_equal_the_posted_invoices(
    api_client, auth, owner, organization, chart, customer, tax_rates
):
    first = _post_invoice(organization, customer, tax_rates)
    second = _post_invoice(organization, customer, tax_rates, quantity="5", unit_price="200")

    response = api_client.get(SALES_REGISTER_URL, FY_PERIOD, **auth(owner, organization))

    assert response.status_code == 200, response.content
    body = response.json()
    assert body["count"] == 2

    totals = body["totals"]
    assert Decimal(totals["grand_total"]) == first.grand_total + second.grand_total
    assert Decimal(totals["taxable_value"]) == first.taxable_value + second.taxable_value

    numbers = [row["number"] for row in body["rows"]]
    assert numbers == ["SI-0001", "SI-0002"]


def test_purchase_register_totals_equal_the_posted_bills(
    api_client, auth, owner, organization, chart, supplier, tax_rates
):
    posted = _post_bill(organization, supplier, tax_rates)

    response = api_client.get(
        PURCHASE_REGISTER_URL, FY_PERIOD, **auth(owner, organization)
    )

    assert response.status_code == 200, response.content
    body = response.json()
    assert body["count"] == 1
    assert body["rows"][0]["kind"] == "BILL"
    assert body["rows"][0]["number"] == "PI-0001"
    assert Decimal(body["totals"]["grand_total"]) == Decimal(posted.grand_total)


# --- Aging -----------------------------------------------------------------------


def test_receivables_aging_buckets_an_outstanding_invoice(
    api_client, auth, owner, organization, posted_invoice
):
    response = api_client.get(
        RECEIVABLES_AGING_URL, LATE, **auth(owner, organization)
    )

    assert response.status_code == 200, response.content
    body = response.json()
    assert body["parties"][0]["party_name"] == "Sunrise Retail"
    assert Decimal(body["parties"][0]["days_over_90"]) == Decimal(posted_invoice.grand_total)
    assert Decimal(body["bucket_totals"]["days_over_90"]) == Decimal(posted_invoice.grand_total)
    assert Decimal(body["total"]) == Decimal(posted_invoice.grand_total)


def test_receivables_aging_nets_off_an_allocation(
    api_client, auth, owner, organization, cash, customer, posted_invoice
):
    receipt = create_payment(
        organization=organization,
        payment_type="RECEIPT",
        customer=customer,
        payment_date=POSTING_DATE,
        amount="500",
        bank_account=cash.pk,
    )
    post_payment(receipt)
    allocate(receipt, amount="500", invoice=posted_invoice)

    response = api_client.get(RECEIVABLES_AGING_URL, LATE, **auth(owner, organization))

    assert Decimal(response.json()["total"]) == Decimal("680.0000")


def test_payables_aging_buckets_an_outstanding_bill(
    api_client, auth, owner, organization, chart, supplier, tax_rates
):
    posted = _post_bill(organization, supplier, tax_rates)

    response = api_client.get(PAYABLES_AGING_URL, LATE, **auth(owner, organization))

    assert response.status_code == 200, response.content
    body = response.json()
    assert body["parties"][0]["party_name"] == "Deccan Wholesale"
    assert Decimal(body["total"]) == Decimal(posted.grand_total)


# --- Party statement -------------------------------------------------------------


def test_party_statement_closing_balance_matches_the_receivable_ledger(
    api_client, auth, owner, organization, chart, customer, posted_invoice
):
    response = api_client.get(
        PARTY_STATEMENT_URL,
        {"party_type": "CUSTOMER", "party_id": str(customer.pk)},
        **auth(owner, organization),
    )

    assert response.status_code == 200, response.content
    body = response.json()
    assert body["party_type"] == "CUSTOMER"
    assert Decimal(body["closing_balance"]) == Decimal(posted_invoice.grand_total)

    # The statement and the ledger are two views of the same receivable.
    trial = api_client.get(
        TRIAL_BALANCE_URL, {"as_of": "2026-03-31"}, **auth(owner, organization)
    ).json()
    ledger = {line["code"]: line for line in trial["lines"]}
    receivable = ledger[chart["by_key"]["AR"].code]
    assert Decimal(body["closing_balance"]) == Decimal(receivable["net_debit"])


def test_party_statement_reflects_a_receipt(
    api_client, auth, owner, organization, cash, customer, posted_invoice
):
    receipt = create_payment(
        organization=organization,
        payment_type="RECEIPT",
        customer=customer,
        payment_date=date(2025, 5, 1),
        amount="500",
        bank_account=cash.pk,
    )
    post_payment(receipt)
    allocate(receipt, amount="500", invoice=posted_invoice)

    response = api_client.get(
        PARTY_STATEMENT_URL,
        {"party_type": "CUSTOMER", "party_id": str(customer.pk)},
        **auth(owner, organization),
    )

    body = response.json()
    assert Decimal(body["total_credit"]) == Decimal("500.0000")
    assert Decimal(body["closing_balance"]) == Decimal("680.0000")
    kinds = [row["kind"] for row in body["rows"]]
    assert kinds == ["INVOICE", "RECEIPT"]


def test_a_statement_for_an_unknown_party_is_refused(
    api_client, auth, owner, organization, chart
):
    response = api_client.get(
        PARTY_STATEMENT_URL,
        {"party_type": "CUSTOMER", "party_id": "00000000-0000-0000-0000-000000000000"},
        **auth(owner, organization),
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_report_parameter"
