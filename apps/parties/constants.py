"""Party vocabulary.

Customers and suppliers are separate tables (a deliberate choice: a customer has a
receivable control account and a credit limit, a supplier has a payable control account
and a self-billing history, and nothing is gained by overloading one table with a
``party_type`` flag). What they *do* share is the vocabulary below, so the two modules
validate and report on parties identically.
"""

from __future__ import annotations

#: The two party kinds, as they appear in URLs, filters and reports.
CUSTOMER = "CUSTOMER"
SUPPLIER = "SUPPLIER"
PARTY_KINDS: tuple[str, ...] = (CUSTOMER, SUPPLIER)

#: GST state codes are the first two digits of a GSTIN and are always numeric.
STATE_CODE_REGEX = r"^[0-9]{2}$"

#: Fallback credit period when neither the party nor organization settings say.
DEFAULT_CREDIT_DAYS = 30
