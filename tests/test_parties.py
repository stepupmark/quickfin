"""Customer and supplier masters: GSTIN validation, isolation and soft delete."""

from __future__ import annotations

import pytest

from apps.parties.services import deactivate_party

CUSTOMERS_URL = "/api/v1/parties/customers/"
SUPPLIERS_URL = "/api/v1/parties/suppliers/"


def test_a_customer_is_created_with_a_valid_gstin(api_client, auth, owner, organization):
    response = api_client.post(
        CUSTOMERS_URL,
        {"name": "Sunrise Retail", "gstin": "27AAPFU0939F1ZV", "state_code": "27"},
        format="json",
        **auth(owner, organization),
    )

    assert response.status_code == 201, response.content
    body = response.json()
    assert body["gstin"] == "27AAPFU0939F1ZV"
    assert body["is_gst_registered"] is True
    assert body["display_state_code"] == "27"


def test_a_supplier_is_created_and_lists_its_payable_side(api_client, auth, owner, organization):
    response = api_client.post(
        SUPPLIERS_URL,
        {"name": "Deccan Wholesale", "gstin": "29AACCT1234M1Z5", "state_code": "29"},
        format="json",
        **auth(owner, organization),
    )

    assert response.status_code == 201, response.content
    assert response.json()["name"] == "Deccan Wholesale"
    assert "payable_account" in response.json()


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "Bad GSTIN Ltd", "gstin": "27ABCDE1234F1Z", "state_code": "27"},
        {"name": "Wrong State Ltd", "gstin": "27AAPFU0939F1ZV", "state_code": "29"},
        {"name": "Bad State Ltd", "state_code": "7"},
    ],
)
def test_a_malformed_gstin_or_state_code_is_rejected(api_client, auth, owner, organization, payload):
    response = api_client.post(
        CUSTOMERS_URL, payload, format="json", **auth(owner, organization)
    )

    assert response.status_code == 400, response.content
    assert response.json()["error"]["code"] == "invalid_party"


def test_a_duplicate_customer_name_is_rejected(api_client, auth, owner, organization, customer):
    response = api_client.post(
        CUSTOMERS_URL,
        {"name": customer.name, "state_code": "27"},
        format="json",
        **auth(owner, organization),
    )

    assert response.status_code == 400, response.content
    assert response.json()["error"]["code"] == "invalid_party"


def test_a_customer_list_against_another_organization_is_refused(
    api_client, auth, owner, organization, customer, other_organization
):
    response = api_client.get(CUSTOMERS_URL, **auth(owner, other_organization))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "tenant_isolation_violation"


def test_a_deactivated_customer_leaves_the_list_but_keeps_its_history(
    api_client, auth, owner, organization, customer, posted_invoice
):
    deactivate_party(customer)

    listing = api_client.get(CUSTOMERS_URL, **auth(owner, organization))
    assert listing.json()["count"] == 0

    # The posted invoice still names the party it was raised against.
    detail = api_client.get(
        f"/api/v1/sales/invoices/{posted_invoice.pk}/", **auth(owner, organization)
    )
    assert detail.status_code == 200
    assert detail.json()["customer_name"] == "Sunrise Retail"
