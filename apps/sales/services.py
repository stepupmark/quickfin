"""Write operations for sales documents.

An invoice and a credit note are the same machine running in opposite directions, so
the lifecycle (create / update / delete / post / void) is written once and pointed at
whichever model the caller asked for. What differs is only:

* the number series (``SI-`` vs ``CN-``),
* which side the customer control account sits on,
* whether revenue is credited (invoice) or returns are debited (credit note).

Posting always goes through :func:`apps.ledger.services.create_journal_entry`, so
balance checking, posted immutability, period locking and audit are inherited rather
than re-implemented.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Iterable

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.core.audit import record_audit, snapshot
from apps.core.constants import AuditAction, DocumentStatus
from apps.core.decimal_utils import ZERO, amount_in_words, as_money, round_off_difference
from apps.core.exceptions import (
    DocumentSettledError,
    DocumentStateError,
    DocumentValidationError,
    InvalidPartyError,
    TenantIsolationError,
)
from apps.ledger.constants import CREDIT_NOTE_SERIES, SystemKey, VoucherType
from apps.ledger.services import (
    allocate_document_number,
    create_journal_entry,
    require_system_account,
    reverse_journal_entry,
)
from apps.sales.models import CreditNote, CreditNoteLine, SalesInvoice, SalesInvoiceLine
from apps.taxation.selectors import find_hsn_code, get_tax_rate
from apps.taxation.services import resolve_supply_type, split_tax

OUTWARD = "OUTWARD"
INWARD = "INWARD"

#: Header fields a caller may set. ``customer`` and ``lines`` are handled separately.
HEADER_FIELDS: tuple[str, ...] = (
    "document_date",
    "due_date",
    "place_of_supply",
    "reference",
    "narration",
    "terms",
)

#: A document's grand total is rounded to the nearest whole rupee; the paisa lands on
#: the round-off account so the total still equals the receivable movement.
ROUNDING_QUANTUM = Decimal("1")


@dataclass(frozen=True)
class DocumentSpec:
    """Everything that differs between an invoice and a credit note."""

    key: str
    model: type
    line_model: type
    entity_type: str
    series: str
    direction: str
    link_field: str


INVOICE = DocumentSpec(
    key="invoice",
    model=SalesInvoice,
    line_model=SalesInvoiceLine,
    entity_type="sales.salesinvoice",
    series=VoucherType.SALES,
    direction=OUTWARD,
    link_field="invoice",
)
CREDIT_NOTE = DocumentSpec(
    key="credit_note",
    model=CreditNote,
    line_model=CreditNoteLine,
    entity_type="sales.creditnote",
    series=CREDIT_NOTE_SERIES,
    direction=INWARD,
    link_field="credit_note",
)

# --- Public API -----------------------------------------------------------------


def create_sales_invoice(*, organization, actor=None, lines: Iterable[dict], **header):
    return _create(INVOICE, organization=organization, actor=actor, lines=lines, header=header)


def update_sales_invoice(document, *, actor=None, lines=None, **header):
    return _update(INVOICE, document, actor=actor, lines=lines, header=header)


def delete_sales_invoice(document, *, actor=None):
    return _delete(INVOICE, document, actor=actor)


def post_sales_invoice(document, *, actor=None, posting_date=None):
    return _post(INVOICE, document, actor=actor, posting_date=posting_date)


def void_sales_invoice(document, *, actor=None, reversal_date=None):
    return _void(INVOICE, document, actor=actor, reversal_date=reversal_date)


def create_credit_note(*, organization, actor=None, against_invoice=None, lines, **header):
    return _create(
        CREDIT_NOTE,
        organization=organization,
        actor=actor,
        lines=lines,
        header=header,
        link=against_invoice,
    )


def update_credit_note(document, *, actor=None, lines=None, **header):
    return _update(CREDIT_NOTE, document, actor=actor, lines=lines, header=header)


def delete_credit_note(document, *, actor=None):
    return _delete(CREDIT_NOTE, document, actor=actor)


def post_credit_note(document, *, actor=None, posting_date=None):
    return _post(CREDIT_NOTE, document, actor=actor, posting_date=posting_date)


def void_credit_note(document, *, actor=None, reversal_date=None):
    return _void(CREDIT_NOTE, document, actor=actor, reversal_date=reversal_date)


# --- Settlement helpers ---------------------------------------------------------


def allocated_amount(document) -> Decimal:
    """How much of a document has been settled by payment allocations.

    Read through the reverse accessor rather than by importing ``payments``: the
    dependency runs sales -> payments, so payments owns the FK and sales only asks.
    """
    manager = getattr(document, "allocations", None)
    if manager is None:  # pragma: no cover - payments app not installed
        return ZERO
    total = manager.aggregate(total=Sum("amount"))["total"]
    return as_money(total or ZERO)


def outstanding_amount(document) -> Decimal:
    """What is still owed on the document - the figure every aging report uses."""
    remainder = as_money(document.grand_total) - allocated_amount(document)
    return remainder if remainder > ZERO else ZERO


# --- Internals ------------------------------------------------------------------


@transaction.atomic
def _create(
    spec: DocumentSpec,
    *,
    organization,
    actor,
    lines: Iterable[dict],
    header: dict[str, Any],
    link=None,
):
    customer = header.pop("customer", None)
    customer = _resolve_customer(organization, customer)
    data = _clean_header(header)
    document_date = data.get("document_date")
    if document_date is None:
        raise DocumentValidationError("A document date is required.", details={"field": "document_date"})
    data.setdefault("due_date", document_date + timedelta(days=customer.credit_days))
    if data.get("due_date") and data["due_date"] < document_date:
        raise DocumentValidationError("The due date cannot precede the document date.")

    data["place_of_supply"] = data.get("place_of_supply") or customer.display_state_code
    supply_type = resolve_supply_type(organization.state_code, data["place_of_supply"])

    prepared_lines, totals = _compute_lines(organization, lines, supply_type)
    if totals["grand_total"] <= ZERO:
        raise DocumentValidationError("A document must have a non-zero total.")

    if spec.direction == INWARD:
        _assert_credit_note_limit(organization, link, totals["taxable_value"])

    number = allocate_document_number(organization, spec.series)
    document = spec.model.objects.create(
        organization=organization,
        number=number,
        customer=customer,
        supply_type=supply_type,
        status=DocumentStatus.DRAFT,
        amount_in_words=amount_in_words(totals["grand_total"]),
        **data,
        **totals,
    )
    if link is not None:
        _link_document(document, spec, link)
        document.save(update_fields=["against_invoice", "updated_at"])

    _write_lines(document, spec, prepared_lines)
    record_audit(
        action=AuditAction.CREATE,
        entity_type=spec.entity_type,
        entity_id=document.pk,
        organization_id=organization.pk,
        entity_label=document.number,
        after=snapshot(document, ["number", "document_date", "grand_total", "status"]),
    )
    return document


@transaction.atomic
def _update(spec: DocumentSpec, document, *, actor, lines, header: dict[str, Any]):
    document = _locked(spec, document)
    _assert_editable(document)

    customer = header.pop("customer", None)
    if customer is not None:
        document.customer = _resolve_customer(document.organization, customer)

    data = _clean_header(header)
    for name, value in data.items():
        setattr(document, name, value)

    document.place_of_supply = document.place_of_supply or document.customer.display_state_code
    document.supply_type = resolve_supply_type(
        document.organization.state_code, document.place_of_supply
    )

    if lines is not None:
        prepared_lines, totals = _compute_lines(document.organization, lines, document.supply_type)
        if totals["grand_total"] <= ZERO:
            raise DocumentValidationError("A document must have a non-zero total.")
        if spec.direction == INWARD:
            _assert_credit_note_limit(
                document.organization, getattr(document, "against_invoice", None), totals["taxable_value"]
            )
        spec.line_model.all_objects.filter(**{spec.link_field + "_id": document.pk}).delete()
        _write_lines(document, spec, prepared_lines)
        for name, value in totals.items():
            setattr(document, name, value)
        document.amount_in_words = amount_in_words(totals["grand_total"])

    before = snapshot(document, ["number", "document_date", "grand_total", "place_of_supply"])
    document.save()
    record_audit(
        action=AuditAction.UPDATE,
        entity_type=spec.entity_type,
        entity_id=document.pk,
        organization_id=document.organization_id,
        entity_label=document.number,
        before=before,
        after=snapshot(document, ["number", "document_date", "grand_total", "place_of_supply"]),
    )
    return document


@transaction.atomic
def _delete(spec: DocumentSpec, document, *, actor):
    document = _locked(spec, document)
    _assert_editable(document)
    before = snapshot(document, ["number", "document_date", "grand_total", "status"])
    document.delete()
    record_audit(
        action=AuditAction.DELETE,
        entity_type=spec.entity_type,
        entity_id=document.pk,
        organization_id=document.organization_id,
        entity_label=str(before.get("number") or ""),
        before=before,
    )
    return document


@transaction.atomic
def _post(spec: DocumentSpec, document, *, actor, posting_date: date | None = None):
    document = _locked(spec, document)
    if document.status != DocumentStatus.DRAFT:
        raise DocumentStateError(
            "Only a draft document can be posted.", details={"status": document.status}
        )
    if not document.lines.exists():
        raise DocumentValidationError("A document needs at least one line before it can be posted.")

    entry = create_journal_entry(
        organization=document.organization,
        entry_date=document.document_date,
        lines=_journal_lines(spec, document),
        voucher_type=VoucherType.SALES,
        narration=document.narration or f"{document.number} - {document.customer.name}",
        reference=document.reference or document.number,
        entry_number=document.number,
        posting_date=posting_date,
        actor=actor,
    )
    document.journal_entry = entry
    document.status = DocumentStatus.POSTED
    document.posted_at = timezone.now()
    document.posted_by = actor
    document.save(
        update_fields=["journal_entry", "status", "posted_at", "posted_by", "updated_at"]
    )
    record_audit(
        action=AuditAction.POST,
        entity_type=spec.entity_type,
        entity_id=document.pk,
        organization_id=document.organization_id,
        entity_label=document.number,
        after={"status": document.status, "journal_entry": str(entry.pk)},
    )
    return document


@transaction.atomic
def _void(spec: DocumentSpec, document, *, actor, reversal_date: date | None = None):
    document = _locked(spec, document)
    if document.status == DocumentStatus.VOID:
        raise DocumentStateError("This document is already void.")
    if document.status == DocumentStatus.DRAFT:
        raise DocumentStateError(
            "A draft document is deleted, not voided.", details={"status": document.status}
        )
    if document.journal_entry is None:  # pragma: no cover - posted implies an entry
        raise DocumentStateError("The document has no journal entry to reverse.")

    settled = allocated_amount(document)
    if settled > ZERO:
        raise DocumentSettledError(
            "This document has payments allocated to it. Remove the allocations first.",
            details={"document_id": str(document.pk), "allocated": format(settled, "f")},
        )

    reverse_journal_entry(
        document.journal_entry,
        reversal_date=reversal_date or document.document_date,
        narration=f"Void {document.number}",
        actor=actor,
    )
    document.status = DocumentStatus.VOID
    document.is_reversed = True
    document.save(update_fields=["status", "is_reversed", "updated_at"])
    record_audit(
        action=AuditAction.VOID,
        entity_type=spec.entity_type,
        entity_id=document.pk,
        organization_id=document.organization_id,
        entity_label=document.number,
        after={"status": document.status},
    )
    return document


# --- Line computation -----------------------------------------------------------


def _compute_lines(organization, lines: Iterable[dict], supply_type: str):
    """Turn the requested lines into stored fields, computing every figure server-side."""
    raw_lines = list(lines or [])
    if not raw_lines:
        raise DocumentValidationError("A document needs at least one line.")

    prepared: list[dict[str, Any]] = []
    totals = {
        "discount_total": ZERO,
        "taxable_value": ZERO,
        "cgst_total": ZERO,
        "sgst_total": ZERO,
        "igst_total": ZERO,
        "cess_total": ZERO,
    }

    for index, raw in enumerate(raw_lines, start=1):
        quantity = as_money(raw.get("quantity", 1) or 1)
        unit_price = as_money(raw.get("unit_price") or ZERO)
        discount = as_money(raw.get("discount") or ZERO)
        if quantity <= ZERO:
            raise DocumentValidationError("A line quantity must be greater than zero.", details={"line": index})
        if discount < ZERO:
            raise DocumentValidationError("A line discount cannot be negative.", details={"line": index})

        taxable = as_money(quantity * unit_price - discount)
        if taxable < ZERO:
            raise DocumentValidationError(
                "A line's discount cannot exceed its value.", details={"line": index}
            )

        tax_rate = _resolve_tax_rate(organization, raw)
        components = split_tax(taxable_value=taxable, tax_rate=tax_rate, supply_type=supply_type)

        prepared.append(
            {
                "line_no": index,
                "item_name": (raw.get("item_name") or raw.get("description") or "Item")[:255],
                "description": raw.get("description") or "",
                "hsn_code": (raw.get("hsn_code") or "")[:8],
                "quantity": quantity,
                "uom": (raw.get("uom") or "NOS")[:16],
                "unit_price": unit_price,
                "discount": discount,
                "taxable_value": components.taxable_value,
                "tax_rate": tax_rate,
                "cgst": components.cgst,
                "sgst": components.sgst,
                "igst": components.igst,
                "cess": components.cess,
                "line_total": components.total,
                "revenue_account": raw.get("revenue_account"),
            }
        )
        totals["discount_total"] += discount
        totals["taxable_value"] += components.taxable_value
        totals["cgst_total"] += components.cgst
        totals["sgst_total"] += components.sgst
        totals["igst_total"] += components.igst
        totals["cess_total"] += components.cess

    subtotal = as_money(
        totals["taxable_value"]
        + totals["cgst_total"]
        + totals["sgst_total"]
        + totals["igst_total"]
        + totals["cess_total"]
    )
    round_off = round_off_difference(subtotal, ROUNDING_QUANTUM)
    totals["round_off"] = round_off
    totals["grand_total"] = as_money(subtotal + round_off)
    return prepared, totals


def _resolve_tax_rate(organization, raw: dict) -> Any:
    """Resolve a line's rate: explicit choice, else the HSN/SAC code's default."""
    rate_id = raw.get("tax_rate")
    if rate_id is not None and not isinstance(rate_id, str) or (
        isinstance(rate_id, str) and rate_id.strip()
    ):
        rate = get_tax_rate(organization.pk, rate_id)
        if rate is None:
            raise DocumentValidationError(
                "The tax rate on a line does not exist.", details={"tax_rate": str(rate_id)}
            )
        return rate

    hsn = raw.get("hsn_code")
    if hsn:
        code = find_hsn_code(organization.pk, hsn)
        if code is not None and code.default_tax_rate is not None:
            return code.default_tax_rate
    return None


def _write_lines(document, spec: DocumentSpec, prepared: list[dict[str, Any]]) -> None:
    spec.line_model.objects.bulk_create(
        [
            spec.line_model(organization=document.organization, **{spec.link_field: document}, **item)
            for item in prepared
        ]
    )


# --- Posting recipe -------------------------------------------------------------


def _journal_lines(spec: DocumentSpec, document) -> list[dict[str, Any]]:
    """Build the balanced entry a sales document posts.

    Invoice (outward)          Credit note (inward)
        Dr AR            total     Dr Sales Returns   taxable
        Cr Sales         taxable   Dr CGST/SGST/IGST  tax
        Cr CGST/SGST/IGST tax      Cr AR              total
    """
    organization = document.organization
    receivable = require_system_account(organization, SystemKey.AR)
    label = f"{document.number} - {document.customer.name}"

    if spec.direction == OUTWARD:
        lines: list[dict[str, Any]] = [
            {"account": receivable, "debit": document.grand_total, "description": label}
        ]
        lines.extend(_revenue_lines(document, organization, side="credit"))
        lines.extend(_tax_lines(document, organization, side="credit"))
        lines.extend(_round_off_lines(document, organization, outward=True))
        return lines

    returns = require_system_account(organization, SystemKey.SALES_RETURNS)
    lines = [{"account": returns, "debit": document.taxable_value, "description": label}]
    lines.extend(_tax_lines(document, organization, side="debit"))
    lines.extend(_round_off_lines(document, organization, outward=False))
    lines.append({"account": receivable, "credit": document.grand_total, "description": label})
    return lines


def _revenue_lines(document, organization, *, side: str) -> list[dict[str, Any]]:
    """Credit revenue, one line per account the document's lines chose."""
    default_account = require_system_account(organization, SystemKey.SALES)
    by_account: dict[Any, Decimal] = defaultdict(lambda: ZERO)
    for line in document.lines.select_related("revenue_account"):
        by_account[line.revenue_account or default_account] += line.taxable_value
    return [
        {"account": account, side: amount, "description": "Sales"}
        for account, amount in by_account.items()
        if amount > ZERO
    ]


def _tax_lines(document, organization, *, side: str) -> list[dict[str, Any]]:
    components = (
        (SystemKey.GST_CGST_OUTPUT, document.cgst_total, "CGST"),
        (SystemKey.GST_SGST_OUTPUT, document.sgst_total, "SGST"),
        (SystemKey.GST_IGST_OUTPUT, document.igst_total, "IGST"),
        (SystemKey.GST_CESS_OUTPUT, document.cess_total, "Cess"),
    )
    return [
        {
            "account": require_system_account(organization, key),
            side: amount,
            "description": name,
        }
        for key, amount, name in components
        if amount > ZERO
    ]


def _round_off_lines(document, organization, *, outward: bool) -> list[dict[str, Any]]:
    """Absorb the paisa left by rounding the total to the nearest rupee."""
    if document.round_off == ZERO:
        return []
    account = require_system_account(organization, SystemKey.ROUND_OFF)
    positive = document.round_off > ZERO
    amount = abs(document.round_off)
    # Rounding up increases the document total: it credits the round-off account on an
    # invoice and debits it on a credit note (which is a mirror of the invoice).
    debit = positive if not outward else not positive
    return [{"account": account, ("debit" if debit else "credit"): amount, "description": "Round off"}]


# --- Helpers --------------------------------------------------------------------


def _locked(spec: DocumentSpec, document):
    """Re-read under a row lock so two concurrent actions cannot both win."""
    return spec.model.all_objects.select_for_update().get(pk=document.pk)


def _assert_editable(document) -> None:
    if document.status != DocumentStatus.DRAFT:
        raise DocumentStateError(
            "Only a draft document can be edited or deleted.",
            details={"status": document.status},
        )


def _resolve_customer(organization, customer):
    if customer is None:
        raise InvalidPartyError(
            "A customer is required on a sales document.", details={"field": "customer"}
        )
    if str(customer.organization_id) != str(organization.pk):
        raise TenantIsolationError(
            "The customer belongs to a different organization.",
            details={"customer_id": str(customer.pk)},
        )
    if not customer.is_active:
        raise InvalidPartyError(
            f"Customer '{customer.name}' is inactive.", details={"customer_id": str(customer.pk)}
        )
    return customer


def _link_document(document, spec: DocumentSpec, link) -> None:
    if spec.key != CREDIT_NOTE.key:  # pragma: no cover - only credit notes link out
        return
    if str(link.organization_id) != str(document.organization_id):
        raise TenantIsolationError(
            "The invoice belongs to a different organization.",
            details={"invoice_id": str(link.pk)},
        )
    document.against_invoice = link


def _assert_credit_note_limit(organization, against_invoice, taxable_value) -> None:
    """A credit note may not exceed the invoice it corrects, unless configured to."""
    if against_invoice is None:
        return
    settings = getattr(organization, "settings", None)
    if settings is not None and settings.allow_credit_note_exceeding_invoice:
        return
    already = (
        CreditNote.all_objects.filter(
            against_invoice=against_invoice, status=DocumentStatus.POSTED
        ).aggregate(total=Sum("taxable_value"))["total"]
        or ZERO
    )
    if as_money(already + taxable_value) > as_money(against_invoice.taxable_value):
        raise DocumentValidationError(
            "The credit note exceeds the invoice it is raised against.",
            details={
                "invoice_id": str(against_invoice.pk),
                "invoice_taxable_value": format(against_invoice.taxable_value, "f"),
                "already_credited": format(as_money(already), "f"),
            },
        )


def _clean_header(header: dict[str, Any]) -> dict[str, Any]:
    data: dict[str, Any] = {}
    for name in HEADER_FIELDS:
        if name in header and header[name] is not None:
            data[name] = header[name]
    for name in ("reference", "narration", "terms"):
        if name in data and isinstance(data[name], str):
            data[name] = data[name].strip()
    return data


__all__ = [
    "CREDIT_NOTE",
    "INVOICE",
    "allocated_amount",
    "create_credit_note",
    "create_sales_invoice",
    "delete_credit_note",
    "delete_sales_invoice",
    "outstanding_amount",
    "post_credit_note",
    "post_sales_invoice",
    "update_credit_note",
    "update_sales_invoice",
    "void_credit_note",
    "void_sales_invoice",
]
