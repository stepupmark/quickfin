"""Sales invoices: numbering, the journal they post, immutability and voiding."""

from __future__ import annotations

from decimal import Decimal

from apps.core.constants import DocumentStatus
from apps.ledger.constants import EntryStatus
from apps.parties.services import create_customer
from apps.sales.services import (
    create_sales_invoice,
    void_sales_invoice,
)
from apps.tenants.models import AccountingPeriod, PeriodStatus
from apps.tenants.services import set_period_status
from tests.conftest import POSTING_DATE

INVOICES_URL = "/api/v1/sales/invoices/"
TRIAL_BALANCE_URL = "/api/v1/reports/trial-balance/"
SALES_REGISTER_URL = "/api/v1/reports/sales-register/"


def test_an_invoice_takes_the_first_number_in_the_si_series(posted_invoice):
    assert posted_invoice.number == "SI-0001"
    assert posted_invoice.status == DocumentStatus.POSTED


def test_posting_writes_one_balanced_journal_entry(posted_invoice):
    entry = posted_invoice.journal_entry

    assert entry is not None
    assert entry.status == EntryStatus.POSTED
    assert entry.entry_number == posted_invoice.number

    lines = list(entry.lines.all())
    debits = sum((line.debit for line in lines), Decimal("0"))
    credits = sum((line.credit for line in lines), Decimal("0"))
    assert debits == credits == Decimal("1180.0000")


def test_posting_an_invoice_moves_the_receivable_by_its_grand_total(
    api_client, auth, owner, organization, posted_invoice, chart
):
    """The assertion that matters most: the AR ledger agrees with the documents."""
    receivable_code = chart["by_key"]["AR"].code

    response = api_client.get(
        TRIAL_BALANCE_URL, {"as_of": "2026-03-31"}, **auth(owner, organization)
    )

    assert response.status_code == 200, response.content
    body = response.json()
    lines = {line["code"]: line for line in body["lines"]}
    assert Decimal(lines[receivable_code]["net_debit"]) == Decimal(
        posted_invoice.grand_total
    )
    assert body["is_balanced"] is True


def test_an_intra_state_invoice_splits_the_tax(posted_invoice):
    # The customer and the seller are both in state 27, so it is CGST + SGST.
    assert posted_invoice.supply_type == "INTRA_STATE"
    assert posted_invoice.cgst_total == Decimal("90")
    assert posted_invoice.sgst_total == Decimal("90")
    assert posted_invoice.igst_total == Decimal("0")
    assert posted_invoice.grand_total == Decimal("1180")


def test_an_inter_state_invoice_carries_igst_only(
    organization, seller_state, chart, tax_rates, customer
):
    far_customer = create_customer(
        organization=organization, name="Bengaluru Traders", gstin="29AACCT1234M1Z5", state_code="29"
    )
    invoice = create_sales_invoice(
        organization=organization,
        customer=far_customer,
        document_date=POSTING_DATE,
        lines=[
            {
                "item_name": "Widget",
                "quantity": "10",
                "unit_price": "100",
                "tax_rate": tax_rates["GST 18%"].pk,
            }
        ],
    )

    assert invoice.supply_type == "INTER_STATE"
    assert invoice.igst_total == Decimal("180")
    assert invoice.cgst_total == Decimal("0")
    assert invoice.grand_total == Decimal("1180")


def test_a_draft_invoice_is_invisible_to_the_sales_register(
    api_client, auth, owner, organization, chart, customer, tax_rates, posted_invoice
):
    create_sales_invoice(
        organization=organization,
        customer=customer,
        document_date=POSTING_DATE,
        lines=[
            {
                "item_name": "Unposted",
                "quantity": "1",
                "unit_price": "5000",
                "tax_rate": tax_rates["GST 18%"].pk,
            }
        ],
    )

    response = api_client.get(
        SALES_REGISTER_URL, {"start": "2025-04-01", "end": "2026-03-31"},
        **auth(owner, organization),
    )

    assert response.status_code == 200, response.content
    body = response.json()
    assert body["count"] == 1
    assert body["rows"][0]["number"] == posted_invoice.number


def test_a_posted_invoice_cannot_be_edited(api_client, auth, owner, organization, posted_invoice):
    response = api_client.put(
        f"{INVOICES_URL}{posted_invoice.pk}/", {}, format="json", **auth(owner, organization)
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "invalid_document_state"


def test_a_posted_invoice_cannot_be_deleted(api_client, auth, owner, organization, posted_invoice):
    response = api_client.delete(
        f"{INVOICES_URL}{posted_invoice.pk}/", **auth(owner, organization)
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "invalid_document_state"


def test_voiding_posts_a_mirror_and_leaves_the_original_untouched(
    organization, posted_invoice
):
    original = posted_invoice.journal_entry
    original_pk = original.pk

    void_sales_invoice(posted_invoice)
    posted_invoice.refresh_from_db()

    assert posted_invoice.status == DocumentStatus.VOID
    assert posted_invoice.is_reversed is True

    # The original voucher is immutable: still posted, same totals.
    original.refresh_from_db()
    assert original.pk == original_pk
    assert original.status == EntryStatus.POSTED
    assert original.total_debit == Decimal("1180.0000")

    # A separate reversal entry mirrors it.
    reversal = original.reversal
    assert reversal.pk != original.pk
    assert reversal.status == EntryStatus.POSTED


def test_an_invoice_dated_inside_a_locked_period_cannot_be_posted(
    api_client, auth, owner, organization, financial_year, chart, customer, tax_rates
):
    """The second assertion that matters most: period locking is enforced on posting."""
    period = AccountingPeriod.all_objects.get(
        organization=organization, period_start__lte=POSTING_DATE, period_end__gte=POSTING_DATE
    )
    set_period_status(period, status=PeriodStatus.LOCKED, actor=owner)

    created = api_client.post(
        INVOICES_URL,
        {
            "document_date": POSTING_DATE.isoformat(),
            "customer": str(customer.pk),
            "lines": [
                {
                    "item_name": "Widget",
                    "quantity": "1",
                    "unit_price": "100",
                    "tax_rate": str(tax_rates["GST 18%"].pk),
                }
            ],
        },
        format="json",
        **auth(owner, organization),
    )
    assert created.status_code == 201, created.content

    response = api_client.post(
        f"{INVOICES_URL}{created.json()['id']}/post/", {}, format="json",
        **auth(owner, organization),
    )

    assert response.status_code == 409, response.content
    assert response.json()["error"]["code"] == "period_locked"


def test_an_invoice_is_created_and_posted_through_the_api(
    api_client, auth, owner, organization, chart, customer, tax_rates
):
    created = api_client.post(
        INVOICES_URL,
        {
            "document_date": POSTING_DATE.isoformat(),
            "customer": str(customer.pk),
            "narration": "April sale",
            "lines": [
                {
                    "item_name": "Widget",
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
    body = created.json()
    assert body["number"] == "SI-0001"
    assert Decimal(body["grand_total"]) == Decimal("1180.0000")

    posted = api_client.post(
        f"{INVOICES_URL}{body['id']}/post/", {}, format="json", **auth(owner, organization)
    )

    assert posted.status_code == 200, posted.content
    assert posted.json()["status"] == DocumentStatus.POSTED
    assert posted.json()["journal_entry_number"] == "SI-0001"


def test_an_invoice_without_a_customer_is_rejected(api_client, auth, owner, organization):
    response = api_client.post(
        INVOICES_URL,
        {
            "document_date": POSTING_DATE.isoformat(),
            "lines": [{"item_name": "Widget", "quantity": "1", "unit_price": "100"}],
        },
        format="json",
        **auth(owner, organization),
    )

    assert response.status_code == 400
