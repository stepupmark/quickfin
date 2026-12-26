"""Receipts, payments and the allocations that settle documents."""

from __future__ import annotations

from decimal import Decimal

from apps.core.constants import DocumentStatus
from apps.ledger.constants import EntryStatus
from apps.payments.services import (
    allocate,
    create_payment,
    post_payment,
    void_payment,
)
from apps.purchasing.services import create_purchase_bill, post_purchase_bill
from tests.conftest import POSTING_DATE

PAYMENTS_URL = "/api/v1/payments/"


def _posted_receipt(organization, customer, bank_account, *, amount="500"):
    payment = create_payment(
        organization=organization,
        payment_type="RECEIPT",
        customer=customer,
        payment_date=POSTING_DATE,
        amount=amount,
        bank_account=bank_account.pk,
    )
    return post_payment(payment)


def test_a_receipt_takes_the_first_number_in_the_rv_series(
    organization, chart, cash, customer
):
    receipt = _posted_receipt(organization, customer, cash)

    assert receipt.number == "RV-0001"
    assert receipt.status == DocumentStatus.POSTED


def test_a_receipt_debits_cash_and_credits_receivables(
    organization, chart, cash, customer
):
    receipt = _posted_receipt(organization, customer, cash, amount="500")

    entry = receipt.journal_entry
    assert entry.status == EntryStatus.POSTED

    balances: dict[str, Decimal] = {}
    for line in entry.lines.select_related("account"):
        balances[line.account.code] = balances.get(line.account.code, Decimal("0")) + (
            line.debit - line.credit
        )

    assert balances[cash.code] == Decimal("500.0000")
    assert balances[chart["by_key"]["AR"].code] == Decimal("-500.0000")


def test_a_partial_allocation_marks_the_invoice_partially_paid(
    organization, chart, cash, customer, posted_invoice
):
    receipt = _posted_receipt(organization, customer, cash, amount="500")

    allocation = allocate(receipt, amount="500", invoice=posted_invoice)
    posted_invoice.refresh_from_db()
    receipt.refresh_from_db()

    assert allocation.amount == Decimal("500")
    assert posted_invoice.status == DocumentStatus.PARTIALLY_PAID
    assert receipt.unallocated_amount == Decimal("0")


def test_a_full_allocation_marks_the_invoice_paid(
    organization, chart, cash, customer, posted_invoice
):
    receipt = _posted_receipt(organization, customer, cash, amount="1180")

    allocate(receipt, amount="1180", invoice=posted_invoice)
    posted_invoice.refresh_from_db()

    assert posted_invoice.status == DocumentStatus.PAID


def test_an_allocation_beyond_the_invoice_is_refused(
    api_client, auth, owner, organization, chart, cash, customer, posted_invoice
):
    receipt = _posted_receipt(organization, customer, cash, amount="2000")

    response = api_client.post(
        f"{PAYMENTS_URL}{receipt.pk}/allocations/",
        {"amount": "2000", "invoice": str(posted_invoice.pk)},
        format="json",
        **auth(owner, organization),
    )

    assert response.status_code == 400, response.content
    assert response.json()["error"]["code"] == "invalid_allocation"


def test_voiding_a_receipt_returns_the_invoice_to_posted(
    organization, chart, cash, customer, posted_invoice
):
    receipt = _posted_receipt(organization, customer, cash, amount="1180")
    allocate(receipt, amount="1180", invoice=posted_invoice)
    posted_invoice.refresh_from_db()
    assert posted_invoice.status == DocumentStatus.PAID

    receipt = void_payment(receipt)
    posted_invoice.refresh_from_db()

    assert posted_invoice.status == DocumentStatus.POSTED
    assert receipt.status == DocumentStatus.VOID


def test_a_payment_debits_payables_and_credits_bank(
    organization, seller_state, chart, cash, supplier, tax_rates
):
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
    bill = post_purchase_bill(bill)

    payment = create_payment(
        organization=organization,
        payment_type="PAYMENT",
        supplier=supplier,
        payment_date=POSTING_DATE,
        amount="1180",
        bank_account=cash.pk,
    )
    posted = post_payment(payment)
    allocate(posted, amount="1180", bill=bill)
    bill.refresh_from_db()

    assert posted.number == "PV-0001"
    assert bill.status == DocumentStatus.PAID

    balances: dict[str, Decimal] = {}
    for line in posted.journal_entry.lines.select_related("account"):
        balances[line.account.code] = balances.get(line.account.code, Decimal("0")) + (
            line.debit - line.credit
        )

    assert balances[chart["by_key"]["AP"].code] == Decimal("1180.0000")
    assert balances[cash.code] == Decimal("-1180.0000")


def test_a_receipt_without_a_customer_is_refused(api_client, auth, owner, organization, cash):
    response = api_client.post(
        PAYMENTS_URL,
        {
            "payment_type": "RECEIPT",
            "payment_date": POSTING_DATE.isoformat(),
            "amount": "500",
            "bank_account": str(cash.pk),
        },
        format="json",
        **auth(owner, organization),
    )

    assert response.status_code == 400, response.content
