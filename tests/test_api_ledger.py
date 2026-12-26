"""HTTP-level tests for the ledger API.

These go through the real middleware chain (JWT authentication, tenant resolution,
idempotent replay) rather than calling services directly, so they cover the wiring
as well as the rules.
"""

from __future__ import annotations

from decimal import Decimal

from apps.ledger.models import JournalEntry

ENTRIES_URL = "/api/v1/ledger/journal-entries/"


def _payload(cash, sales, amount="1000.0000"):
    return {
        "entry_date": "2025-04-15",
        "voucher_type": "JOURNAL",
        "narration": "Cash sale",
        "lines": [
            {"account": str(cash.pk), "debit": amount},
            {"account": str(sales.pk), "credit": amount},
        ],
    }


def test_creating_a_balanced_entry_returns_201(api_client, auth, owner, org_context, chart, cash, sales):
    response = api_client.post(
        ENTRIES_URL, _payload(cash, sales), format="json", **auth(owner, org_context)
    )

    assert response.status_code == 201, response.content
    body = response.json()
    assert body["status"] == "POSTED"
    assert body["entry_number"] == "JV-0001"
    assert Decimal(body["total_debit"]) == Decimal("1000.0000")
    assert len(body["lines"]) == 2
    assert body["is_reversed"] is False


def test_an_unbalanced_entry_returns_400(api_client, auth, owner, org_context, chart, cash, sales):
    payload = _payload(cash, sales)
    payload["lines"][1]["credit"] = "900.0000"

    response = api_client.post(ENTRIES_URL, payload, format="json", **auth(owner, org_context))

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "unbalanced_journal_entry"
    assert error["details"]["difference"] == "100.0000"


def test_a_single_line_entry_returns_400(api_client, auth, owner, org_context, chart, cash):
    response = api_client.post(
        ENTRIES_URL,
        {
            "entry_date": "2025-04-15",
            "lines": [{"account": str(cash.pk), "debit": "10.0000"}],
        },
        format="json",
        **auth(owner, org_context),
    )

    assert response.status_code == 400


def test_a_posted_entry_exposes_no_update_endpoint(
    api_client, auth, owner, org_context, chart, cash, sales
):
    created = api_client.post(
        ENTRIES_URL, _payload(cash, sales), format="json", **auth(owner, org_context)
    ).json()

    response = api_client.put(
        f"{ENTRIES_URL}{created['id']}/",
        {"narration": "tampered"},
        format="json",
        **auth(owner, org_context),
    )

    assert response.status_code == 405


def test_reversing_over_http_creates_a_mirror_entry(
    api_client, auth, owner, org_context, chart, cash, sales
):
    created = api_client.post(
        ENTRIES_URL, _payload(cash, sales), format="json", **auth(owner, org_context)
    ).json()

    response = api_client.post(
        f"{ENTRIES_URL}{created['id']}/reverse/", {}, format="json", **auth(owner, org_context)
    )

    assert response.status_code == 201, response.content
    body = response.json()
    assert body["reversal_of"] == created["id"]
    assert Decimal(body["total_debit"]) == Decimal(created["total_credit"])
    assert Decimal(body["total_credit"]) == Decimal(created["total_debit"])


def test_a_read_only_role_cannot_create_entries(
    api_client, auth, auditor, auditor_membership, org_context, chart, cash, sales
):
    response = api_client.post(
        ENTRIES_URL, _payload(cash, sales), format="json", **auth(auditor, org_context)
    )

    assert response.status_code == 403


def test_a_read_only_role_can_list_entries(
    api_client, auth, owner, auditor, auditor_membership, org_context, chart, cash, sales
):
    api_client.post(ENTRIES_URL, _payload(cash, sales), format="json", **auth(owner, org_context))

    response = api_client.get(ENTRIES_URL, **auth(auditor, org_context))

    assert response.status_code == 200
    assert response.json()["count"] == 1


def test_a_request_for_another_organization_is_refused(
    api_client, auth, owner, org_context, other_organization, chart
):
    response = api_client.get(ENTRIES_URL, **auth(owner, other_organization))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "tenant_isolation_violation"


def test_an_anonymous_request_is_rejected(api_client, org_context):
    response = api_client.get(ENTRIES_URL)

    assert response.status_code == 401


def test_an_idempotency_key_replays_instead_of_double_posting(
    api_client, auth, owner, org_context, chart, cash, sales
):
    payload = _payload(cash, sales)
    headers = {**auth(owner, org_context), "HTTP_IDEMPOTENCY_KEY": "sale-2025-04-15-001"}

    first = api_client.post(ENTRIES_URL, payload, format="json", **headers)
    second = api_client.post(ENTRIES_URL, payload, format="json", **headers)

    assert first.status_code == 201, first.content
    assert second.status_code == 201, second.content
    assert first.json()["entry_number"] == second.json()["entry_number"]
    assert JournalEntry.all_objects.filter(organization=org_context).count() == 1


def test_the_same_key_with_a_different_payload_is_a_conflict(
    api_client, auth, owner, org_context, chart, cash, sales
):
    headers = {**auth(owner, org_context), "HTTP_IDEMPOTENCY_KEY": "sale-conflict-001"}

    first = api_client.post(
        ENTRIES_URL, _payload(cash, sales), format="json", **headers
    )
    second = api_client.post(
        ENTRIES_URL, _payload(cash, sales, amount="250.0000"), format="json", **headers
    )

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "idempotency_conflict"


def test_seeding_defaults_over_http_is_idempotent(api_client, auth, owner, org_context):
    url = "/api/v1/ledger/accounts/seed-defaults/"

    first = api_client.post(url, {}, format="json", **auth(owner, org_context))
    second = api_client.post(url, {}, format="json", **auth(owner, org_context))

    assert first.status_code == 200
    assert first.json()["created"] > 0
    assert second.json()["created"] == 0
