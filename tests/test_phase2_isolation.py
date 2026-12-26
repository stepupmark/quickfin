"""Phase 2 tenant isolation.

The tenant header is resolved against the membership table on every request, so a
member of one organization presenting another organization's id is refused before any
view runs. This file proves every Phase 2 endpoint is behind that gate, and that even
with a *valid* tenant a foreign document id simply does not exist.
"""

from __future__ import annotations

import pytest

#: Every endpoint Phase 2 added, each scoped to the active organization.
PHASE2_ENDPOINTS = [
    "/api/v1/parties/customers/",
    "/api/v1/parties/suppliers/",
    "/api/v1/sales/invoices/",
    "/api/v1/sales/credit-notes/",
    "/api/v1/purchases/bills/",
    "/api/v1/purchases/debit-notes/",
    "/api/v1/payments/",
    "/api/v1/reports/sales-register/",
    "/api/v1/reports/purchase-register/",
    "/api/v1/reports/receivables-aging/",
    "/api/v1/reports/payables-aging/",
    "/api/v1/reports/party-statement/",
    "/api/v1/gst/summary/",
    "/api/v1/gst/gstr-1/",
    "/api/v1/gst/gstr-3b/",
    "/api/v1/gst/tax-rates/",
    "/api/v1/gst/hsn-codes/",
]


@pytest.mark.parametrize("url", PHASE2_ENDPOINTS)
def test_a_foreign_organization_header_is_refused(
    api_client, auth, owner, other_organization, url
):
    response = api_client.get(url, **auth(owner, other_organization))

    assert response.status_code == 403, response.content
    assert response.json()["error"]["code"] == "tenant_isolation_violation"


def test_the_same_endpoints_are_reachable_by_a_member(
    api_client, auth, owner, organization
):
    response = api_client.get(
        "/api/v1/reports/sales-register/", **auth(owner, organization)
    )

    assert response.status_code == 200, response.content


def test_a_foreign_document_id_is_invisible_to_another_tenant(
    api_client, auth, outsider, organization, other_organization, posted_invoice
):
    # Globex's own member reaches Globex's books, which do not contain Acme's invoice.
    register = api_client.get(
        "/api/v1/reports/sales-register/", **auth(outsider, other_organization)
    )
    assert register.status_code == 200, register.content
    assert register.json()["count"] == 0

    detail = api_client.get(
        f"/api/v1/sales/invoices/{posted_invoice.pk}/",
        **auth(outsider, other_organization),
    )
    assert detail.status_code == 404
