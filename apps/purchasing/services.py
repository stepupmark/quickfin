"""Write operations for purchasing documents.

The mirror of :mod:`apps.sales.services`: a bill and a debit note are the same machine
running in opposite directions, so the lifecycle (create / update / delete / post / void)
is written once and pointed at whichever model the caller asked for. What differs is only
the number series (``PI-`` vs ``DN-``), which side the supplier control account sits on,
and whether input tax credit is claimed or capitalised.

Two flags on the document change the posting recipe without changing the model:

* ``itc_eligible = False`` - the tax is capitalised into the expense instead of claimed
  as input credit, which is how an ineligible bill is represented;
* ``reverse_charge = True`` - the tax is self-assessed: input credit and output liability
  are both posted, and the payable is the taxable value (a supplier under RCM does not
  bill GST).

Posting always goes through :func:`apps.ledger.services.create_journal_entry`, so balance
checking, posted immutability, period locking and audit are inherited rather than
re-implemented.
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
from apps.ledger.constants import DEBIT_NOTE_SERIES, SystemKey, VoucherType
from apps.ledger.services import (
    allocate_document_number,
    create_journal_entry,
    require_system_account,
    reverse_journal_entry,
)
from apps.purchasing.models import (
    DebitNote,
    DebitNoteLine,
    PurchaseBill,
    PurchaseBillLine,
)
from apps.taxation.selectors import find_hsn_code, get_tax_rate
from apps.taxation.services import resolve_supply_type, split_tax

OUTWARD = "OUTWARD"
INWARD = "INWARD"

#: Header fields a caller may set. ``supplier`` and ``lines`` are handled separately.
HEADER_FIELDS: tuple[str, ...] = (
    "document_date",
    "due_date",
    "supplier_bill_no",
    "supplier_bill_date",
    "place_of_supply",
    "reference",
    "narration",
    "terms",
    "itc_eligible",
    "reverse_charge",
)

#: A document's grand total is rounded to the nearest whole rupee; the paisa lands on
#: the round-off account so the total still equals the payable movement.
ROUNDING_QUANTUM = Decimal("1")


@dataclass(frozen=True)
class DocumentSpec:
    """Everything that differs between a bill and a debit note."""

    key: str
    model: type
    line_model: type
    entity_type: str
    series: str
    direction: str
    link_field: str


BILL = DocumentSpec(
    key="bill",
    model=PurchaseBill,
    line_model=PurchaseBillLine,
    entity_type="purchasing.purchasebill",
    series=VoucherType.PURCHASE,
    direction=OUTWARD,
    link_field="bill",
)
DEBIT_NOTE = DocumentSpec(
    key="debit_note",
    model=DebitNote,
    line_model=DebitNoteLine,
    entity_type="purchasing.debitnote",
    series=DEBIT_NOTE_SERIES,
    direction=INWARD,
    link_field="debit_note",
)

# --- Public API -----------------------------------------------------------------


def create_purchase_bill(*, organization, actor=None, lines: Iterable[dict], **header):
    return _create(BILL, organization=organization, actor=actor, lines=lines, header=header)


def update_purchase_bill(document, *, actor=None, lines=None, **header):
    return _update(BILL, document, actor=actor, lines=lines, header=header)


def delete_purchase_bill(document, *, actor=None):
    return _delete(BILL, document, actor=actor)


def post_purchase_bill(document, *, actor=None, posting_date=None):
    return _post(BILL, document, actor=actor, posting_date=posting_date)


def void_purchase_bill(document, *, actor=None, reversal_date=None):
    return _void(BILL, document, actor=actor, reversal_date=reversal_date)


def create_debit_note(*, organization, actor=None, against_bill=None, lines, **header):
    return _create(
        DEBIT_NOTE,
        organization=organization,
        actor=actor,
        lines=lines,
        header=header,
        link=against_bill,
    )


def update_debit_note(document, *, actor=None, lines=None, **header):
    return _update(DEBIT_NOTE, document, actor=actor, lines=lines, header=header)


def delete_debit_note(document, *, actor=None):
    return _delete(DEBIT_NOTE, document, actor=actor)


def post_debit_note(document, *, actor=None, posting_date=None):
    return _post(DEBIT_NOTE, document, actor=actor, posting_date=posting_date)


def void_debit_note(document, *, actor=None, reversal_date=None):
    return _void(DEBIT_NOTE, document, actor=actor, reversal_date=reversal_date)


# --- Settlement helpers ---------------------------------------------------------


def allocated_amount(document) -> Decimal:
    """How much of a document has been settled by payment allocations.

    Read through the reverse accessor rather than by importing ``payments``: the
    dependency runs purchasing -> payments, so payments owns the FK and purchasing only
    asks.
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
    supplier = header.pop("supplier", None)
    supplier = _resolve_supplier(organization, supplier)
    data = _clean_header(header)
    document_date = data.get("document_date")
    if document_date is None:
        raise DocumentValidationError(
            "A document date is required.", details={"field": "document_date"}
        )
    data.setdefault("due_date", document_date + timedelta(days=supplier.credit_days))
    if data.get("due_date") and data["due_date"] < document_date:
        raise DocumentValidationError("The due date cannot precede the document date.")

    data["place_of_supply"] = data.get("place_of_supply") or supplier.display_state_code
    supply_type = resolve_supply_type(organization.state_code, data["place_of_supply"])

    prepared_lines, totals = _compute_lines(organization, lines, supply_type)
    if totals["grand_total"] <= ZERO:
        raise DocumentValidationError("A document must have a non-zero total.")

    number = allocate_document_number(organization, spec.series)
    document = spec.model.objects.create(
        organization=organization,
        number=number,
        supplier=supplier,
        supply_type=supply_type,
        status=DocumentStatus.DRAFT,
        amount_in_words=amount_in_words(totals["grand_total"]),
        **data,
        **totals,
    )
    if link is not None:
        _link_document(document, spec, link)
        document.save(update_fields=["against_bill", "updated_at"])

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

    supplier = header.pop("supplier", None)
    if supplier is not None:
        document.supplier = _resolve_supplier(document.organization, supplier)

    data = _clean_header(header)
    for name, value in data.items():
        setattr(document, name, value)

    document.place_of_supply = document.place_of_supply or document.supplier.display_state_code
    document.supply_type = resolve_supply_type(
        document.organization.state_code, document.place_of_supply
    )

    if lines is not None:
        prepared_lines, totals = _compute_lines(
            document.organization, lines, document.supply_type
        )
        if totals["grand_total"] <= ZERO:
            raise DocumentValidationError("A document must have a non-zero total.")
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
        voucher_type=VoucherType.PURCHASE,
        narration=document.narration or f"{document.number} - {document.supplier.name}",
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
            raise DocumentValidationError(
                "A line quantity must be greater than zero.", details={"line": index}
            )
        if discount < ZERO:
            raise DocumentValidationError(
                "A line discount cannot be negative.", details={"line": index}
            )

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
                "expense_account": raw.get("expense_account"),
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
    """Build the balanced entry a purchasing document posts.

    Bill (outward)                       Debit note (inward) - the mirror
        Dr Purchases        taxable          Dr AP                 total
        Dr CGST/SGST/IGST   input tax        Cr Purchase Returns    taxable
        [Dr Round Off       round_off]       Cr CGST/SGST/IGST      input tax
        Cr AP               total            [Cr Round Off          round_off]

    ``itc_eligible = False`` capitalises the tax into the expense instead of claiming
    input credit; ``reverse_charge = True`` self-assesses the tax (input credit and
    output liability both) and reduces the payable to the taxable value, because a
    supplier under RCM does not bill GST.
    """
    organization = document.organization
    payable = require_system_account(organization, SystemKey.AP)
    label = f"{document.number} - {document.supplier.name}"
    control_amount = document.taxable_value if document.reverse_charge else document.grand_total

    if spec.direction == OUTWARD:
        lines: list[dict[str, Any]] = _expense_lines(document, organization, side="debit")
        lines.extend(_input_tax_lines(document, organization, side="debit"))
        if document.reverse_charge:
            lines.extend(_output_tax_lines(document, organization, side="credit"))
        lines.extend(_round_off_lines(document, organization, control_debited=False))
        lines.append({"account": payable, "credit": control_amount, "description": label})
        return lines

    lines = [{"account": payable, "debit": control_amount, "description": label}]
    lines.extend(_purchase_return_lines(document, organization, side="credit"))
    lines.extend(_input_tax_lines(document, organization, side="credit"))
    if document.reverse_charge:
        lines.extend(_output_tax_lines(document, organization, side="debit"))
    lines.extend(_round_off_lines(document, organization, control_debited=True))
    return lines


def _expense_lines(document, organization, *, side: str) -> list[dict[str, Any]]:
    """Debit the expense, one line per account the document's lines chose."""
    default_account = require_system_account(organization, SystemKey.PURCHASES)
    by_account: dict[Any, Decimal] = defaultdict(lambda: ZERO)
    for line in document.lines.select_related("expense_account"):
        by_account[line.expense_account or default_account] += line.taxable_value
    if not document.itc_eligible and document.tax_total > ZERO:
        # Ineligible ITC is capitalised: the tax becomes part of the cost rather than a
        # claimable credit. It lands on the default Purchases account so the entry always
        # balances exactly.
        by_account[default_account] += document.tax_total
    return [
        {"account": account, side: amount, "description": "Purchases"}
        for account, amount in by_account.items()
        if amount > ZERO
    ]


def _purchase_return_lines(document, organization, *, side: str) -> list[dict[str, Any]]:
    returns = require_system_account(organization, SystemKey.PURCHASE_RETURNS)
    amount = document.taxable_value
    if not document.itc_eligible:
        amount = as_money(amount + document.tax_total)
    if amount <= ZERO:
        return []
    return [{"account": returns, side: amount, "description": "Purchase returns"}]


def _input_tax_lines(document, organization, *, side: str) -> list[dict[str, Any]]:
    """The input tax credit claimed on a bill, or reversed on a debit note."""
    if not document.itc_eligible:
        return []
    components = (
        (SystemKey.GST_CGST_INPUT, document.cgst_total, "CGST input"),
        (SystemKey.GST_SGST_INPUT, document.sgst_total, "SGST input"),
        (SystemKey.GST_IGST_INPUT, document.igst_total, "IGST input"),
        (SystemKey.GST_CESS_INPUT, document.cess_total, "Cess input"),
    )
    return [
        {"account": require_system_account(organization, key), side: amount, "description": name}
        for key, amount, name in components
        if amount > ZERO
    ]


def _output_tax_lines(document, organization, *, side: str) -> list[dict[str, Any]]:
    """The self-assessed GST liability a reverse-charge bill creates."""
    components = (
        (SystemKey.GST_CGST_OUTPUT, document.cgst_total, "CGST payable (RCM)"),
        (SystemKey.GST_SGST_OUTPUT, document.sgst_total, "SGST payable (RCM)"),
        (SystemKey.GST_IGST_OUTPUT, document.igst_total, "IGST payable (RCM)"),
        (SystemKey.GST_CESS_OUTPUT, document.cess_total, "Cess payable (RCM)"),
    )
    return [
        {"account": require_system_account(organization, key), side: amount, "description": name}
        for key, amount, name in components
        if amount > ZERO
    ]


def _round_off_lines(document, organization, *, control_debited: bool) -> list[dict[str, Any]]:
    """Absorb the paisa left by rounding the total to the nearest rupee.

    Rounding up increases the amount payable: the round-off account is debited when the
    control account is credited (a bill) and credited when it is debited (a debit note).
    """
    if document.round_off == ZERO:
        return []
    account = require_system_account(organization, SystemKey.ROUND_OFF)
    positive = document.round_off > ZERO
    amount = abs(document.round_off)
    debit = not positive if control_debited else positive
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


def _resolve_supplier(organization, supplier):
    if supplier is None:
        raise InvalidPartyError(
            "A supplier is required on a purchasing document.", details={"field": "supplier"}
        )
    if str(supplier.organization_id) != str(organization.pk):
        raise TenantIsolationError(
            "The supplier belongs to a different organization.",
            details={"supplier_id": str(supplier.pk)},
        )
    if not supplier.is_active:
        raise InvalidPartyError(
            f"Supplier '{supplier.name}' is inactive.", details={"supplier_id": str(supplier.pk)}
        )
    return supplier


def _link_document(document, spec: DocumentSpec, link) -> None:
    if spec.key != DEBIT_NOTE.key:  # pragma: no cover - only debit notes link out
        return
    if str(link.organization_id) != str(document.organization_id):
        raise TenantIsolationError(
            "The bill belongs to a different organization.",
            details={"bill_id": str(link.pk)},
        )
    document.against_bill = link


def _clean_header(header: dict[str, Any]) -> dict[str, Any]:
    data: dict[str, Any] = {}
    for name in HEADER_FIELDS:
        if name in header and header[name] is not None:
            data[name] = header[name]
    for name in ("reference", "narration", "terms", "supplier_bill_no"):
        if name in data and isinstance(data[name], str):
            data[name] = data[name].strip()
    return data


__all__ = [
    "BILL",
    "DEBIT_NOTE",
    "allocated_amount",
    "create_debit_note",
    "create_purchase_bill",
    "delete_debit_note",
    "delete_purchase_bill",
    "outstanding_amount",
    "post_debit_note",
    "post_purchase_bill",
    "update_debit_note",
    "update_purchase_bill",
    "void_debit_note",
    "void_purchase_bill",
]
