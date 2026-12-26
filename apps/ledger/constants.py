"""Ledger vocabulary: account types, entry states and voucher types."""

from __future__ import annotations

from django.db import models


class AccountType(models.TextChoices):
    ASSET = "ASSET", "Asset"
    LIABILITY = "LIABILITY", "Liability"
    EQUITY = "EQUITY", "Equity"
    INCOME = "INCOME", "Income"
    EXPENSE = "EXPENSE", "Expense"


class BalanceSide(models.TextChoices):
    DEBIT = "DEBIT", "Debit"
    CREDIT = "CREDIT", "Credit"


#: Asset and expense accounts increase on the debit side; the rest increase on credit.
DEBIT_BALANCE_ACCOUNT_TYPES = frozenset({AccountType.ASSET, AccountType.EXPENSE})


def normal_balance(account_type: str) -> str:
    """Return the side on which an account of ``account_type`` naturally grows."""
    return (
        BalanceSide.DEBIT
        if account_type in DEBIT_BALANCE_ACCOUNT_TYPES
        else BalanceSide.CREDIT
    )


class EntryStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    POSTED = "POSTED", "Posted"
    VOID = "VOID", "Void"


class VoucherType(models.TextChoices):
    JOURNAL = "JOURNAL", "Journal"
    PAYMENT = "PAYMENT", "Payment"
    RECEIPT = "RECEIPT", "Receipt"
    SALES = "SALES", "Sales"
    PURCHASE = "PURCHASE", "Purchase"
    CONTRA = "CONTRA", "Contra"
    OPENING = "OPENING", "Opening Balance"


#: Document number prefixes, so a voucher's origin is readable at a glance.
VOUCHER_PREFIXES: dict[str, str] = {
    VoucherType.JOURNAL: "JV",
    VoucherType.PAYMENT: "PV",
    VoucherType.RECEIPT: "RV",
    VoucherType.SALES: "SI",
    VoucherType.PURCHASE: "PI",
    VoucherType.CONTRA: "CV",
    VoucherType.OPENING: "OB",
}

#: Number series for documents that are not themselves voucher types.
#:
#: A credit note posts as a ``SALES`` voucher but must not consume invoice numbers,
#: so it draws from its own series. Series codes and prefixes stay one-to-one, which
#: is what keeps ``JournalEntry.entry_number`` unique across every document type.
CREDIT_NOTE_SERIES = "CREDIT_NOTE"
DEBIT_NOTE_SERIES = "DEBIT_NOTE"

DOCUMENT_SERIES_PREFIXES: dict[str, str] = {
    **VOUCHER_PREFIXES,
    CREDIT_NOTE_SERIES: "CN",
    DEBIT_NOTE_SERIES: "DN",
}

#: Fields that may change when a draft entry becomes posted - and nothing else.
POST_TRANSITION_FIELDS = frozenset(
    {"status", "posted_at", "posted_by", "posting_date", "updated_at"}
)


class SystemKey(models.TextChoices):
    """Stable handles for the accounts the posting engine has to locate.

    Documents never post to a hard-coded account code. They ask for, say, "the
    accounts-receivable account" and get whichever account this organization holds the
    key on - so recoding or renaming the chart does not break the engine.
    """

    CASH = "CASH", "Cash in hand"
    BANK = "BANK", "Bank"
    AR = "AR", "Accounts receivable"
    AP = "AP", "Accounts payable"
    SALES = "SALES", "Sales - goods"
    SALES_SERVICES = "SALES_SERVICES", "Sales - services"
    SALES_RETURNS = "SALES_RETURNS", "Sales returns"
    PURCHASES = "PURCHASES", "Purchases"
    PURCHASE_RETURNS = "PURCHASE_RETURNS", "Purchase returns"
    ROUND_OFF = "ROUND_OFF", "Round off"
    GST_CGST_OUTPUT = "GST_CGST_OUTPUT", "CGST output payable"
    GST_SGST_OUTPUT = "GST_SGST_OUTPUT", "SGST output payable"
    GST_IGST_OUTPUT = "GST_IGST_OUTPUT", "IGST output payable"
    GST_CESS_OUTPUT = "GST_CESS_OUTPUT", "Cess output payable"
    GST_CGST_INPUT = "GST_CGST_INPUT", "CGST input credit"
    GST_SGST_INPUT = "GST_SGST_INPUT", "SGST input credit"
    GST_IGST_INPUT = "GST_IGST_INPUT", "IGST input credit"
    GST_CESS_INPUT = "GST_CESS_INPUT", "Cess input credit"
