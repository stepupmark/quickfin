"""Write operations for receipts, payments and allocations.

A receipt and a payment are the same machine running in opposite directions, so the
lifecycle (create / update / delete / post / void) is written once and pointed at
whichever direction the caller asked for. What differs is only:

* the number series (``RV-`` vs ``PV-``),
* which party table the payment hangs off (customer vs supplier),
* which control account sits on the other side (AR vs AP),
* the direction of the cash/bank movement.

Posting goes through :func:`apps.ledger.services.create_journal_entry`. Allocation does
**not** post anything: one payment is one journal entry, and allocation only decides which
documents that AR/AP movement belongs to, then refreshes their settlement status.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.core.audit import record_audit, snapshot
from apps.core.constants import AuditAction, DocumentStatus
from apps.core.decimal_utils import ZERO, as_money
from apps.core.exceptions import (
    DocumentStateError,
    DocumentValidationError,
    InvalidAllocationError,
    InvalidPartyError,
    TenantIsolationError,
)
from apps.core.managers import AllObjectsManager
from apps.ledger.constants import SystemKey, VoucherType
from apps.ledger.services import (
    allocate_document_number,
    create_journal_entry,
    require_system_account,
    reverse_journal_entry,
)
from apps.parties.selectors import get_customer, get_supplier
from apps.payments.constants import PaymentType
from apps.payments.models import Payment, PaymentAllocation
from apps.purchasing.services import outstanding_amount as bill_outstanding
from apps.sales.services import outstanding_amount as invoice_outstanding

#: Header fields a caller may set. ``payment_type`` chooses the direction.
HEADER_FIELDS: tuple[str, ...] = (
    "payment_date",
    "mode",
    "bank_account",
    "instrument_no",
    "reference",
    "narration",
    "amount",
)


@dataclass(frozen=True)
class PaymentSpec:
    """Everything that differs between a receipt and a payment."""

    payment_type: str
    series: str
    voucher_type: str
    party_field: str
    control_key: str
    entity_type: str


RECEIPT = PaymentSpec(
    payment_type=PaymentType.RECEIPT,
    series=VoucherType.RECEIPT,
    voucher_type=VoucherType.RECEIPT,
    party_field="customer",
    control_key=SystemKey.AR,
    entity_type="payments.payment",
)
PAYMENT = PaymentSpec(
    payment_type=PaymentType.PAYMENT,
    series=VoucherType.PAYMENT,
    voucher_type=VoucherType.PAYMENT,
    party_field="supplier",
    control_key=SystemKey.AP,
    entity_type="payments.payment",
)

SPECS: dict[str, PaymentSpec] = {
    PaymentType.RECEIPT: RECEIPT,
    PaymentType.PAYMENT: PAYMENT,
}

# --- Public API -----------------------------------------------------------------


def create_payment(*, organization, actor=None, **header):
    return _create(organization=organization, actor=actor, header=header)


def update_payment(payment: Payment, *, actor=None, **header):
    return _update(payment, actor=actor, header=header)


def delete_payment(payment: Payment, *, actor=None):
    return _delete(payment, actor=actor)


def post_payment(payment: Payment, *, actor=None, posting_date: date | None = None):
    return _post(payment, actor=actor, posting_date=posting_date)


def void_payment(payment: Payment, *, actor=None, reversal_date: date | None = None):
    return _void(payment, actor=actor, reversal_date=reversal_date)


@transaction.atomic
def allocate(payment: Payment, *, amount, invoice=None, bill=None, actor=None) -> PaymentAllocation:
    """Apply part of a posted payment to an invoice (receipt) or bill (payment)."""
    payment = _locked(payment)
    if payment.status != DocumentStatus.POSTED:
        raise DocumentStateError(
            "Only a posted payment can be allocated.", details={"status": payment.status}
        )

    document = _resolve_target(payment, invoice=invoice, bill=bill)
    value = as_money(amount)
    if value <= ZERO:
        raise InvalidAllocationError("An allocation must be greater than zero.")

    unallocated = as_money(payment.unallocated_amount)
    if value > unallocated:
        raise InvalidAllocationError(
            "The allocation exceeds the payment's unallocated amount.",
            details={
                "payment_id": str(payment.pk),
                "unallocated": format(unallocated, "f"),
                "requested": format(value, "f"),
            },
        )

    outstanding = _outstanding(document)
    if value > outstanding:
        raise InvalidAllocationError(
            "The allocation exceeds the document's outstanding amount.",
            details={
                "document_id": str(document.pk),
                "outstanding": format(outstanding, "f"),
                "requested": format(value, "f"),
            },
        )

    allocation = PaymentAllocation.objects.create(
        organization=payment.organization,
        payment=payment,
        amount=value,
        invoice=invoice,
        bill=bill,
    )
    payment.unallocated_amount = as_money(unallocated - value)
    payment.save(update_fields=["unallocated_amount", "updated_at"])
    refresh_document_status(document)

    record_audit(
        action=AuditAction.ALLOCATE,
        entity_type="payments.allocation",
        entity_id=allocation.pk,
        organization_id=payment.organization_id,
        entity_label=f"{payment.number} -> {document}",
        after={
            "payment": payment.number,
            "amount": format(value, "f"),
            "document": str(document.pk),
        },
    )
    return allocation


@transaction.atomic
def deallocate(allocation: PaymentAllocation, *, actor=None) -> None:
    """Remove an allocation, returning the money to the payment's unallocated pool."""
    allocation = PaymentAllocation.all_objects.select_for_update().get(pk=allocation.pk)
    payment = _locked(allocation.payment)
    document = allocation.document
    amount = as_money(allocation.amount)

    PaymentAllocation.all_objects.filter(pk=allocation.pk).delete()
    payment.unallocated_amount = as_money(as_money(payment.unallocated_amount) + amount)
    payment.save(update_fields=["unallocated_amount", "updated_at"])
    if document is not None:
        refresh_document_status(document)

    record_audit(
        action=AuditAction.DEALLOCATE,
        entity_type="payments.allocation",
        entity_id=allocation.pk,
        organization_id=payment.organization_id,
        entity_label=f"{payment.number} -> {document}",
        before={"amount": format(amount, "f")},
    )


# --- Settlement bookkeeping -----------------------------------------------------


def refresh_document_status(document) -> None:
    """Recompute a document's settlement status from its allocations.

    A document is ``PAID`` when the allocations cover its total, ``PARTIALLY_PAID`` when
    they cover part of it, and back to ``POSTED`` when none remain. A void or draft
    document is left alone.
    """
    if document is None:
        return
    if document.status in {DocumentStatus.DRAFT, DocumentStatus.VOID}:
        return

    allocated = as_money(
        PaymentAllocation.all_objects.filter(
            **{("invoice" if _is_invoice(document) else "bill"): document}
        ).aggregate(total=Sum("amount"))["total"]
        or ZERO
    )
    total = as_money(document.grand_total)
    if allocated <= ZERO:
        status = DocumentStatus.POSTED
    elif allocated < total:
        status = DocumentStatus.PARTIALLY_PAID
    else:
        status = DocumentStatus.PAID

    if document.status != status:
        document.status = status
        document.save(update_fields=["status", "updated_at"])


def _is_invoice(document) -> bool:
    return document.__class__.__name__ == "SalesInvoice"


def _outstanding(document) -> Decimal:
    return invoice_outstanding(document) if _is_invoice(document) else bill_outstanding(document)


# --- Internals ------------------------------------------------------------------


@transaction.atomic
def _create(*, organization, actor, header: dict[str, Any]):
    payment_type = header.pop("payment_type", None)
    spec = SPECS.get(payment_type)
    if spec is None:
        raise DocumentValidationError(
            "A payment needs a payment_type of RECEIPT or PAYMENT.",
            details={"payment_type": str(payment_type)},
        )

    party = _resolve_party(spec, organization, header.pop(spec.party_field, None))
    bank_account = _resolve_bank_account(organization, header.pop("bank_account", None))
    # Pop ``amount`` before ``_clean_header`` so it is not passed twice to ``create()``.
    amount = as_money(header.pop("amount", None) or ZERO)
    if amount <= ZERO:
        raise DocumentValidationError("A payment must have an amount greater than zero.")
    data = _clean_header(header)
    if not data.get("payment_date"):
        raise DocumentValidationError(
            "A payment date is required.", details={"field": "payment_date"}
        )

    number = allocate_document_number(organization, spec.series)
    payment = Payment.objects.create(
        organization=organization,
        number=number,
        payment_type=spec.payment_type,
        bank_account=bank_account,
        amount=amount,
        unallocated_amount=amount,
        status=DocumentStatus.DRAFT,
        **{spec.party_field: party},
        **data,
    )
    record_audit(
        action=AuditAction.CREATE,
        entity_type=spec.entity_type,
        entity_id=payment.pk,
        organization_id=organization.pk,
        entity_label=payment.number,
        after=snapshot(payment, ["number", "payment_date", "amount", "status"]),
    )
    return payment


@transaction.atomic
def _update(payment: Payment, *, actor, header: dict[str, Any]):
    payment = _locked(payment)
    if payment.status != DocumentStatus.DRAFT:
        raise DocumentStateError(
            "Only a draft payment can be edited.", details={"status": payment.status}
        )

    data = _clean_header(header)
    if "bank_account" in data:
        data["bank_account"] = _resolve_bank_account(payment.organization, data["bank_account"])
    for name, value in data.items():
        setattr(payment, name, value)

    if "amount" in header and header["amount"] is not None:
        amount = as_money(header["amount"])
        if amount <= ZERO:
            raise DocumentValidationError("A payment must have an amount greater than zero.")
        payment.amount = amount
        payment.unallocated_amount = amount

    before = snapshot(payment, ["number", "payment_date", "amount", "mode", "status"])
    payment.save()
    record_audit(
        action=AuditAction.UPDATE,
        entity_type="payments.payment",
        entity_id=payment.pk,
        organization_id=payment.organization_id,
        entity_label=payment.number,
        before=before,
        after=snapshot(payment, ["number", "payment_date", "amount", "mode", "status"]),
    )
    return payment


@transaction.atomic
def _delete(payment: Payment, *, actor):
    payment = _locked(payment)
    if payment.status != DocumentStatus.DRAFT:
        raise DocumentStateError(
            "Only a draft payment can be deleted.", details={"status": payment.status}
        )
    before = snapshot(payment, ["number", "payment_date", "amount", "status"])
    payment.delete()
    record_audit(
        action=AuditAction.DELETE,
        entity_type="payments.payment",
        entity_id=payment.pk,
        organization_id=payment.organization_id,
        entity_label=str(before.get("number") or ""),
        before=before,
    )
    return payment


@transaction.atomic
def _post(payment: Payment, *, actor, posting_date: date | None = None):
    payment = _locked(payment)
    if payment.status != DocumentStatus.DRAFT:
        raise DocumentStateError(
            "Only a draft payment can be posted.", details={"status": payment.status}
        )
    if payment.bank_account is None:
        raise DocumentValidationError("A payment needs a cash or bank account before it is posted.")

    spec = SPECS[payment.payment_type]
    entry = create_journal_entry(
        organization=payment.organization,
        entry_date=payment.payment_date,
        lines=_journal_lines(spec, payment),
        voucher_type=spec.voucher_type,
        narration=payment.narration or f"{payment.number} - {payment.party.name}",
        reference=payment.reference or payment.number,
        entry_number=payment.number,
        posting_date=posting_date,
        actor=actor,
    )
    payment.journal_entry = entry
    payment.status = DocumentStatus.POSTED
    payment.posted_at = timezone.now()
    payment.posted_by = actor
    payment.save(
        update_fields=["journal_entry", "status", "posted_at", "posted_by", "updated_at"]
    )
    record_audit(
        action=AuditAction.POST,
        entity_type=spec.entity_type,
        entity_id=payment.pk,
        organization_id=payment.organization_id,
        entity_label=payment.number,
        after={"status": payment.status, "journal_entry": str(entry.pk)},
    )
    return payment


@transaction.atomic
def _void(payment: Payment, *, actor, reversal_date: date | None = None):
    payment = _locked(payment)
    if payment.status == DocumentStatus.VOID:
        raise DocumentStateError("This payment is already void.")
    if payment.status == DocumentStatus.DRAFT:
        raise DocumentStateError("A draft payment is deleted, not voided.")
    if payment.journal_entry is None:  # pragma: no cover - posted implies an entry
        raise DocumentStateError("The payment has no journal entry to reverse.")

    affected = [
        allocation.document
        for allocation in PaymentAllocation.all_objects.filter(payment=payment).select_related(
            "invoice", "bill"
        )
    ]
    PaymentAllocation.all_objects.filter(payment=payment).delete()

    reverse_journal_entry(
        payment.journal_entry,
        reversal_date=reversal_date or payment.payment_date,
        narration=f"Void {payment.number}",
        actor=actor,
    )
    payment.unallocated_amount = as_money(payment.amount)
    payment.status = DocumentStatus.VOID
    payment.is_reversed = True
    payment.save(update_fields=["unallocated_amount", "status", "is_reversed", "updated_at"])

    for document in affected:
        refresh_document_status(document)

    record_audit(
        action=AuditAction.VOID,
        entity_type="payments.payment",
        entity_id=payment.pk,
        organization_id=payment.organization_id,
        entity_label=payment.number,
        after={"status": payment.status},
    )
    return payment


# --- Posting recipe -------------------------------------------------------------


def _journal_lines(spec: PaymentSpec, payment: Payment) -> list[dict[str, Any]]:
    """Receipt: ``Dr Cash/Bank - Cr AR``. Payment: ``Dr AP - Cr Cash/Bank``."""
    label = f"{payment.number} - {payment.party.name}"
    account = payment.bank_account
    control = require_system_account(payment.organization, spec.control_key)
    if spec.payment_type == PaymentType.RECEIPT:
        return [
            {"account": account, "debit": payment.amount, "description": label},
            {"account": control, "credit": payment.amount, "description": label},
        ]
    return [
        {"account": control, "debit": payment.amount, "description": label},
        {"account": account, "credit": payment.amount, "description": label},
    ]


# --- Helpers --------------------------------------------------------------------


def _locked(payment: Payment) -> Payment:
    return Payment.all_objects.select_for_update().get(pk=payment.pk)


def _resolve_party(spec: PaymentSpec, organization, party_id):
    label = "customer" if spec.party_field == "customer" else "supplier"
    if party_id is None:
        raise InvalidPartyError(
            f"A {label} is required on a payment.", details={"field": label}
        )
    getter = get_customer if spec.party_field == "customer" else get_supplier
    # Accept either a party id (what the API sends) or an instance (what a caller
    # holding the object passes), the same way ``_resolve_bank_account`` does.
    party = (
        party_id
        if hasattr(party_id, "organization_id")
        else getter(organization.pk, party_id)
    )
    if party is None:
        raise InvalidPartyError(
            f"The {label} does not exist.", details={f"{label}_id": str(party_id)}
        )
    if str(party.organization_id) != str(organization.pk):
        raise TenantIsolationError(
            f"The {label} belongs to a different organization.",
            details={f"{label}_id": str(party.pk)},
        )
    if not party.is_active:
        raise InvalidPartyError(
            f"{label.title()} '{party.name}' is inactive.",
            details={f"{label}_id": str(party.pk)},
        )
    return party


def _resolve_bank_account(organization, account_id):
    if account_id is None:
        return None
    if hasattr(account_id, "organization_id"):  # already an Account instance
        account = account_id
    else:
        from apps.ledger.selectors import get_account

        account = get_account(organization.pk, account_id)
    if account is None:
        raise DocumentValidationError(
            "The cash/bank account does not exist.", details={"account_id": str(account_id)}
        )
    if str(account.organization_id) != str(organization.pk):
        raise TenantIsolationError(
            "The cash/bank account belongs to a different organization.",
            details={"account_id": str(account.pk)},
        )
    if account.is_group or not account.is_active:
        raise DocumentValidationError(
            f"Account {account.code} cannot receive a payment.",
            details={"account_id": str(account.pk)},
        )
    return account


def _resolve_target(payment: Payment, *, invoice, bill):
    if payment.payment_type == PaymentType.RECEIPT:
        if invoice is None or bill is not None:
            raise InvalidAllocationError("A receipt can only be allocated to a sales invoice.")
        document = invoice
    else:
        if bill is None or invoice is not None:
            raise InvalidAllocationError("A payment can only be allocated to a purchase bill.")
        document = bill

    if str(document.organization_id) != str(payment.organization_id):
        raise TenantIsolationError("The document belongs to a different organization.")
    if document.status in {DocumentStatus.DRAFT, DocumentStatus.VOID}:
        raise DocumentStateError(
            "Only a posted document can receive an allocation.",
            details={"status": document.status},
        )
    return document


def _clean_header(header: dict[str, Any]) -> dict[str, Any]:
    data: dict[str, Any] = {}
    for name in HEADER_FIELDS:
        if name in header and header[name] is not None:
            data[name] = header[name]
    for name in ("instrument_no", "reference", "narration"):
        if name in data and isinstance(data[name], str):
            data[name] = data[name].strip()
    return data


__all__ = [
    "PAYMENT",
    "RECEIPT",
    "allocate",
    "create_payment",
    "deallocate",
    "delete_payment",
    "post_payment",
    "refresh_document_status",
    "update_payment",
    "void_payment",
]
