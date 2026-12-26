"""Shared fixtures for the FinLedger AI test suite.

The suite runs against PostgreSQL on purpose: the invariants under test - the GiST
exclusion constraint that makes accounting periods non-overlapping, and the
deferrable constraint triggers that make an unbalanced entry uncommittable - are
enforced by the database engine, so there is nothing to prove on SQLite.
"""

from __future__ import annotations

from datetime import date

import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts_rbac.models import User
from apps.accounts_rbac.services import add_membership
from apps.core.constants import RoleCode
from apps.core.context import clear_request_context, set_request_context
from apps.ledger.models import Account
from apps.ledger.services import seed_chart_of_accounts
from apps.parties.services import create_customer, create_supplier
from apps.sales.services import create_sales_invoice, post_sales_invoice
from apps.taxation.models import TaxRate
from apps.taxation.services import seed_default_tax_rates
from apps.tenants.services import create_financial_year, create_organization

#: Password used by every fixture user. Meets the configured validators.
PASSWORD = "Str0ng-Passw0rd!"

#: The financial year every ledger fixture runs inside, and a date within it.
FY_START = date(2025, 4, 1)
FY_END = date(2026, 3, 31)
POSTING_DATE = date(2025, 4, 15)

#: Pattern-valid GSTINs, each agreeing with the state code beside it.
SELLER_STATE = "27"  # Maharashtra
CUSTOMER_GSTIN = "27AAPFU0939F1ZV"  # Maharashtra - intra-state against the seller
SUPPLIER_GSTIN = "29AACCT1234M1Z5"  # Karnataka


@pytest.fixture(autouse=True)
def _isolated_request_context():
    """Start and end every test with an empty ``contextvars`` context.

    Without this, an organization pinned by one test could silently scope the
    ``TenantManager`` of the next one.
    """
    clear_request_context()
    yield
    clear_request_context()


@pytest.fixture
def owner(db) -> User:
    return User.objects.create_user(
        email="owner@acme.test", password=PASSWORD, full_name="Ada Owner"
    )


@pytest.fixture
def auditor(db) -> User:
    return User.objects.create_user(
        email="auditor@acme.test", password=PASSWORD, full_name="Al Audit"
    )


@pytest.fixture
def outsider(db) -> User:
    return User.objects.create_user(
        email="outsider@globex.test", password=PASSWORD, full_name="Ola Outsider"
    )


@pytest.fixture
def organization(owner) -> object:
    """The organization every ledger fixture hangs off (owner: Super Admin)."""
    return create_organization(name="Acme Traders", owner=owner)


@pytest.fixture
def other_organization(outsider):
    """A second, unrelated tenant, used to prove isolation."""
    return create_organization(name="Globex Corp", owner=outsider)


@pytest.fixture
def auditor_membership(auditor, organization, owner):
    """Gives ``auditor`` read-only access to ``organization``."""
    return add_membership(
        organization=organization, user=auditor, role=RoleCode.AUDITOR, actor=owner
    )


@pytest.fixture
def org_context(organization):
    """Pin the request context so ``TenantManager`` auto-filters to the organization."""
    set_request_context(organization=organization)
    yield organization
    clear_request_context()


@pytest.fixture
def financial_year(organization):
    """FY 2025-26 with its twelve monthly periods generated."""
    return create_financial_year(
        organization=organization,
        name="FY 2025-26",
        start_date=FY_START,
        end_date=FY_END,
    )


@pytest.fixture
def chart(organization, financial_year):
    """The seeded chart of accounts, indexed by ``system_key`` and by ``code``."""
    seed_chart_of_accounts(organization)
    accounts = list(Account.all_objects.filter(organization=organization))
    return {
        "all": accounts,
        "by_code": {account.code: account for account in accounts},
        "by_key": {
            account.system_key: account
            for account in accounts
            if account.system_key
        },
    }


@pytest.fixture
def cash(chart):
    """1010 Cash in Hand."""
    return chart["by_key"]["CASH"]


@pytest.fixture
def sales(chart):
    """4010 Sales - Goods."""
    return chart["by_key"]["SALES"]


@pytest.fixture
def rent(chart):
    """5030 Rent - a postable leaf expense account."""
    return chart["by_code"]["5030"]


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def auth():
    """Build request headers carrying a real JWT plus the tenant header.

    Real tokens are used deliberately: the tenant middleware authenticates the raw
    Django request *before* DRF runs, so ``force_authenticate`` would bypass the very
    code path under test.
    """

    def _headers(user, organization):
        token = RefreshToken.for_user(user).access_token
        return {
            "HTTP_AUTHORIZATION": f"Bearer {token}",
            "HTTP_X_ORGANIZATION_ID": str(organization.pk),
        }

    return _headers


# --- Phase 2 fixtures ------------------------------------------------------------


@pytest.fixture
def seller_state(organization):
    """Pin the selling state so intra-state vs inter-state is decidable in a test."""
    organization.state_code = SELLER_STATE
    organization.save(update_fields=["state_code"])
    return SELLER_STATE


@pytest.fixture
def tax_rates(organization):
    """The standard GST slabs for ``organization``, keyed by name (``"GST 18%"``)."""
    seed_default_tax_rates(organization)
    return {
        rate.name: rate for rate in TaxRate.all_objects.filter(organization=organization)
    }


@pytest.fixture
def customer(organization):
    """A registered customer in the seller's own state - so it buys intra-state."""
    return create_customer(
        organization=organization,
        name="Sunrise Retail",
        gstin=CUSTOMER_GSTIN,
        state_code=SELLER_STATE,
        credit_days=15,
    )


@pytest.fixture
def supplier(organization):
    """A registered supplier in Karnataka - inter-state against the seller."""
    return create_supplier(
        organization=organization,
        name="Deccan Wholesale",
        gstin=SUPPLIER_GSTIN,
        state_code="29",
    )


@pytest.fixture
def posted_invoice(organization, chart, customer, tax_rates):
    """A posted 10 x 100 @ 18% invoice: 1000 taxable, 1180.0000 receivable."""
    invoice = create_sales_invoice(
        organization=organization,
        customer=customer,
        document_date=POSTING_DATE,
        lines=[
            {
                "item_name": "Widget",
                "quantity": "10",
                "unit_price": "100",
                "hsn_code": "8471",
                "tax_rate": tax_rates["GST 18%"].pk,
            }
        ],
    )
    return post_sales_invoice(invoice)
