"""GST returns: the GSTR-1 shape, the GSTR-3B net, and the HSN summary."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from apps.purchasing.services import create_purchase_bill, post_purchase_bill

GST_SUMMARY_URL = "/api/v1/gst/summary/"
GSTR1_URL = "/api/v1/gst/gstr-1/"
GSTR3B_URL = "/api/v1/gst/gstr-3b/"

PERIOD = {"start": "2025-04-01", "end": "2026-03-31"}


def _posted_bill(organization, supplier, tax_rates):
    bill = create_purchase_bill(
        organization=organization,
        supplier=supplier,
        document_date=date(2025, 4, 20),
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


def test_gstr1_reports_the_b2b_invoice_and_its_totals(
    api_client, auth, owner, organization, posted_invoice
):
    response = api_client.get(GSTR1_URL, PERIOD, **auth(owner, organization))

    assert response.status_code == 200, response.content
    body = response.json()

    assert len(body["b2b"]) == 1
    invoice = body["b2b"][0]
    assert invoice["invoice_number"] == "SI-0001"
    assert invoice["party_gstin"] == "27AAPFU0939F1ZV"
    assert invoice["supply_type"] == "INTRA_STATE"

    totals = body["b2b_totals"]
    assert Decimal(totals["invoice_value"]) == Decimal("1180")
    assert Decimal(totals["taxable_value"]) == Decimal("1000")
    assert Decimal(totals["cgst"]) == Decimal("90")
    assert Decimal(totals["sgst"]) == Decimal("90")
    assert Decimal(totals["igst"]) == Decimal("0")


def test_gstr1_summarises_by_rate_and_by_hsn(
    api_client, auth, owner, organization, posted_invoice
):
    response = api_client.get(GSTR1_URL, PERIOD, **auth(owner, organization))
    body = response.json()

    rate_wise = body["rate_wise"]
    assert len(rate_wise) == 1
    assert Decimal(str(rate_wise[0]["key"])) == Decimal("18")
    assert Decimal(rate_wise[0]["taxable_value"]) == Decimal("1000")

    hsn = body["hsn_summary"]
    assert len(hsn) == 1
    assert hsn[0]["key"] == "8471"
    assert Decimal(hsn[0]["quantity"]) == Decimal("10")


def test_gstr3b_nets_output_tax_against_input_tax_credit(
    api_client, auth, owner, organization, seller_state, supplier, tax_rates, posted_invoice
):
    # An intra-state sale (CGST + SGST) and an inter-state purchase (IGST ITC).
    _posted_bill(organization, supplier, tax_rates)

    response = api_client.get(GSTR3B_URL, PERIOD, **auth(owner, organization))

    assert response.status_code == 200, response.content
    body = response.json()

    outward = body["outward_taxable_supplies"]
    assert Decimal(outward["taxable_value"]) == Decimal("1000")
    assert Decimal(outward["cgst"]) == Decimal("90")
    assert Decimal(outward["sgst"]) == Decimal("90")
    assert Decimal(outward["igst"]) == Decimal("0")

    itc = body["itc_available"]
    assert Decimal(itc["igst"]) == Decimal("180")

    payable = body["tax_payable"]
    assert Decimal(payable["cgst"]) == Decimal("90")
    assert Decimal(payable["sgst"]) == Decimal("90")
    assert Decimal(payable["igst"]) == Decimal("-180")
    assert Decimal(payable["total"]) == Decimal("0")


def test_gst_summary_nets_the_two_sides(
    api_client, auth, owner, organization, seller_state, supplier, tax_rates, posted_invoice
):
    _posted_bill(organization, supplier, tax_rates)

    response = api_client.get(GST_SUMMARY_URL, PERIOD, **auth(owner, organization))

    assert response.status_code == 200, response.content
    body = response.json()

    assert Decimal(body["outward"]["tax_total"]) == Decimal("180")
    assert Decimal(body["inward_itc"]["tax_total"]) == Decimal("180")
    assert Decimal(body["net_tax_payable"]) == Decimal("0")
