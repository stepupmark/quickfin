"""Reporting queries over the posted ledger.

Every figure comes from ``POSTED`` journal lines only - a draft is invisible to
reports by construction. Amounts are returned as ``Decimal``; the serializers turn
them into fixed-scale strings.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date
from decimal import Decimal

from django.db.models import Sum

from apps.core.constants import DocumentStatus
from apps.core.decimal_utils import ZERO, as_money
from apps.ledger.constants import AccountType, EntryStatus
from apps.ledger.models import JournalEntry, JournalLine
from apps.payments.models import Payment, PaymentAllocation
from apps.purchasing.models import DebitNote, PurchaseBill
from apps.sales.models import CreditNote, SalesInvoice, SalesInvoiceLine

#: A document counts as part of the books once it has been posted. Drafts and voids
#: are invisible to every register, statement and return built here.
POSTED_DOCUMENT_STATUSES = (
    DocumentStatus.POSTED,
    DocumentStatus.PARTIALLY_PAID,
    DocumentStatus.PAID,
)

#: Aging buckets, oldest last. The labels are the API contract.
AGING_BUCKETS = ("0-30", "31-60", "61-90", "90+")


def _as_uuid(value):
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


def _amount(value) -> Decimal:
    return value if value is not None else ZERO


def _posted_lines(organization_id, *, start: date | None = None, end: date | None = None):
    queryset = JournalLine.all_objects.filter(
        organization_id=_as_uuid(organization_id), entry__status=EntryStatus.POSTED
    )
    if start is not None:
        queryset = queryset.filter(entry__entry_date__gte=start)
    if end is not None:
        queryset = queryset.filter(entry__entry_date__lte=end)
    return queryset


def _per_account(organization_id, *, start=None, end=None):
    return (
        _posted_lines(organization_id, start=start, end=end)
        .values("account_id", "account__code", "account__name", "account__account_type")
        .annotate(debit=Sum("debit"), credit=Sum("credit"))
        .order_by("account__code")
    )


def trial_balance(organization_id, *, as_of: date | None = None, start: date | None = None) -> dict:
    """Per-account debit/credit totals for a period, with a balancing check."""
    lines: list[dict] = []
    total_debit = ZERO
    total_credit = ZERO

    for row in _per_account(organization_id, start=start, end=as_of):
        debit = _amount(row["debit"])
        credit = _amount(row["credit"])
        balance = debit - credit
        net_debit = balance if balance > 0 else ZERO
        net_credit = -balance if balance < 0 else ZERO
        total_debit += net_debit
        total_credit += net_credit
        lines.append(
            {
                "account_id": str(row["account_id"]),
                "code": row["account__code"],
                "name": row["account__name"],
                "account_type": row["account__account_type"],
                "debit_total": debit,
                "credit_total": credit,
                "net_debit": net_debit,
                "net_credit": net_credit,
                "balance": balance,
            }
        )

    return {
        "start": start,
        "as_of": as_of,
        "lines": lines,
        "total_debit": total_debit,
        "total_credit": total_credit,
        "is_balanced": total_debit == total_credit,
    }


def general_ledger(
    organization_id,
    *,
    account_id,
    date_from: date | None = None,
    date_to: date | None = None,
) -> dict:
    """Movements on one account, with an opening and a running balance."""
    base = _posted_lines(organization_id).filter(account_id=account_id)

    opening = ZERO
    if date_from is not None:
        aggregate = base.filter(entry__entry_date__lt=date_from).aggregate(
            debit=Sum("debit"), credit=Sum("credit")
        )
        opening = _amount(aggregate["debit"]) - _amount(aggregate["credit"])

    window = base
    if date_from is not None:
        window = window.filter(entry__entry_date__gte=date_from)
    if date_to is not None:
        window = window.filter(entry__entry_date__lte=date_to)

    totals = window.aggregate(debit=Sum("debit"), credit=Sum("credit"))
    total_debit = _amount(totals["debit"])
    total_credit = _amount(totals["credit"])

    running = opening
    rows: list[dict] = []
    for line in window.select_related("entry").order_by(
        "entry__entry_date", "entry__entry_number", "line_no"
    ):
        running = running + line.debit - line.credit
        rows.append(
            {
                "entry_id": str(line.entry_id),
                "entry_number": line.entry.entry_number,
                "entry_date": line.entry.entry_date,
                "narration": line.entry.narration,
                "description": line.description,
                "debit": line.debit,
                "credit": line.credit,
                "balance": running,
            }
        )

    return {
        "date_from": date_from,
        "date_to": date_to,
        "opening_balance": opening,
        "rows": rows,
        "total_debit": total_debit,
        "total_credit": total_credit,
        "closing_balance": opening + total_debit - total_credit,
    }


def profit_and_loss(
    organization_id, *, start: date | None = None, end: date | None = None
) -> dict:
    """Income less expenses over a period."""
    income_lines: list[dict] = []
    expense_lines: list[dict] = []
    total_income = ZERO
    total_expense = ZERO

    for row in _per_account(organization_id, start=start, end=end):
        debit = _amount(row["debit"])
        credit = _amount(row["credit"])
        entry = {
            "account_id": str(row["account_id"]),
            "code": row["account__code"],
            "name": row["account__name"],
        }
        if row["account__account_type"] == AccountType.INCOME:
            amount = credit - debit
            total_income += amount
            income_lines.append({**entry, "amount": amount})
        elif row["account__account_type"] == AccountType.EXPENSE:
            amount = debit - credit
            total_expense += amount
            expense_lines.append({**entry, "amount": amount})

    return {
        "start": start,
        "end": end,
        "income_lines": income_lines,
        "expense_lines": expense_lines,
        "total_income": total_income,
        "total_expense": total_expense,
        "net_profit": total_income - total_expense,
    }


def balance_sheet(organization_id, *, as_of: date | None = None) -> dict:
    """Assets, liabilities and equity as at a date.

    Current-period earnings (income less expenses to date) are folded into equity so
    that the sheet balances without a period-close step.
    """
    assets: list[dict] = []
    liabilities: list[dict] = []
    equity: list[dict] = []
    total_assets = ZERO
    total_liabilities = ZERO
    total_equity = ZERO
    current_earnings = ZERO

    for row in _per_account(organization_id, end=as_of):
        debit = _amount(row["debit"])
        credit = _amount(row["credit"])
        account_type = row["account__account_type"]
        line = {
            "account_id": str(row["account_id"]),
            "code": row["account__code"],
            "name": row["account__name"],
        }
        if account_type == AccountType.ASSET:
            amount = debit - credit
            total_assets += amount
            assets.append({**line, "amount": amount})
        elif account_type == AccountType.LIABILITY:
            amount = credit - debit
            total_liabilities += amount
            liabilities.append({**line, "amount": amount})
        elif account_type == AccountType.EQUITY:
            amount = credit - debit
            total_equity += amount
            equity.append({**line, "amount": amount})
        elif account_type == AccountType.INCOME:
            current_earnings += credit - debit
        elif account_type == AccountType.EXPENSE:
            current_earnings -= debit - credit

    equity_with_earnings = total_equity + current_earnings
    liabilities_and_equity = total_liabilities + equity_with_earnings

    return {
        "as_of": as_of,
        "assets": assets,
        "liabilities": liabilities,
        "equity": equity,
        "total_assets": total_assets,
        "total_liabilities": total_liabilities,
        "total_equity": equity_with_earnings,
        "current_earnings": current_earnings,
        "total_liabilities_and_equity": liabilities_and_equity,
        "difference": total_assets - liabilities_and_equity,
        "is_balanced": total_assets == liabilities_and_equity,
    }


# --- Book-keeping documents -----------------------------------------------------
#
# Registers, statements and returns read *business documents* rather than ledger lines,
# because a journal line carries no party. Only posted documents count, so a draft never
# appears in a register and a voided document disappears from one.


def _documents(model, organization_id, *, start: date | None = None, end: date | None = None):
    queryset = model.all_objects.filter(
        organization_id=_as_uuid(organization_id), status__in=POSTED_DOCUMENT_STATUSES
    )
    if start is not None:
        queryset = queryset.filter(document_date__gte=start)
    if end is not None:
        queryset = queryset.filter(document_date__lte=end)
    return queryset


def day_book(organization_id, *, start: date | None = None, end: date | None = None) -> dict:
    """Every posted voucher in a window, with its lines - the journal in date order."""
    entries = JournalEntry.all_objects.filter(
        organization_id=_as_uuid(organization_id), status=EntryStatus.POSTED
    )
    if start is not None:
        entries = entries.filter(entry_date__gte=start)
    if end is not None:
        entries = entries.filter(entry_date__lte=end)

    rows: list[dict] = []
    total_debit = ZERO
    total_credit = ZERO
    for entry in entries.prefetch_related("lines__account").order_by(
        "entry_date", "entry_number"
    ):
        rows.append(
            {
                "entry_id": str(entry.pk),
                "entry_number": entry.entry_number,
                "entry_date": entry.entry_date,
                "voucher_type": entry.voucher_type,
                "narration": entry.narration,
                "reference": entry.reference,
                "total_debit": entry.total_debit,
                "total_credit": entry.total_credit,
                "lines": [
                    {
                        "account_code": line.account.code,
                        "account_name": line.account.name,
                        "description": line.description,
                        "debit": line.debit,
                        "credit": line.credit,
                    }
                    for line in entry.lines.all()
                ],
            }
        )
        total_debit += entry.total_debit
        total_credit += entry.total_credit

    return {
        "start": start,
        "end": end,
        "rows": rows,
        "total_debit": total_debit,
        "total_credit": total_credit,
    }


def sales_register(organization_id, *, start: date | None = None, end: date | None = None) -> dict:
    """Posted sales invoices and credit notes, with period totals."""
    rows = _register_rows(
        invoices=_documents(SalesInvoice, organization_id, start=start, end=end),
        notes=_documents(CreditNote, organization_id, start=start, end=end),
        party_attr="customer",
        invoice_kind="INVOICE",
        note_kind="CREDIT_NOTE",
    )
    return {"start": start, "end": end, "count": len(rows), "totals": _register_totals(rows), "rows": rows}


def purchase_register(organization_id, *, start: date | None = None, end: date | None = None) -> dict:
    """Posted purchase bills and debit notes, with period totals."""
    rows = _register_rows(
        invoices=_documents(PurchaseBill, organization_id, start=start, end=end),
        notes=_documents(DebitNote, organization_id, start=start, end=end),
        party_attr="supplier",
        invoice_kind="BILL",
        note_kind="DEBIT_NOTE",
    )
    return {"start": start, "end": end, "count": len(rows), "totals": _register_totals(rows), "rows": rows}


def _register_rows(*, invoices, notes, party_attr, invoice_kind, note_kind) -> list[dict]:
    rows: list[dict] = []
    for kind, queryset in ((invoice_kind, invoices), (note_kind, notes)):
        for document in queryset.select_related(party_attr):
            party = getattr(document, party_attr)
            rows.append(
                {
                    "kind": kind,
                    "document_id": str(document.pk),
                    "number": document.number,
                    "document_date": document.document_date,
                    "due_date": document.due_date,
                    "party_id": str(party.pk),
                    "party_name": party.name,
                    "party_gstin": getattr(party, "gstin", "") or "",
                    "place_of_supply": document.place_of_supply,
                    "supply_type": document.supply_type,
                    "taxable_value": document.taxable_value,
                    "cgst": document.cgst_total,
                    "sgst": document.sgst_total,
                    "igst": document.igst_total,
                    "cess": document.cess_total,
                    "grand_total": document.grand_total,
                    "status": document.status,
                }
            )
    rows.sort(key=lambda row: (row["document_date"], row["number"]))
    return rows


def _register_totals(rows: list[dict]) -> dict:
    fields = ("taxable_value", "cgst", "sgst", "igst", "cess", "grand_total")
    return {field: sum((row[field] for row in rows), ZERO) for field in fields}


# --- Aging ----------------------------------------------------------------------


def _allocated_map(organization_id, field: str) -> dict:
    """How much has been settled per document, in one query rather than one per row."""
    rows = (
        PaymentAllocation.all_objects.filter(
            organization_id=_as_uuid(organization_id), **{f"{field}__isnull": False}
        )
        .values(field)
        .annotate(total=Sum("amount"))
    )
    return {row[field]: as_money(row["total"] or ZERO) for row in rows}


def _bucket_for(days: int) -> str:
    if days <= 30:
        return AGING_BUCKETS[0]
    if days <= 60:
        return AGING_BUCKETS[1]
    if days <= 90:
        return AGING_BUCKETS[2]
    return AGING_BUCKETS[3]


def _aging(organization_id, *, model, allocated_field: str, party_attr: str, as_of: date | None) -> dict:
    as_of = as_of or date.today()
    allocated = _allocated_map(organization_id, allocated_field)
    parties: dict[object, dict] = {}
    bucket_totals = {bucket: ZERO for bucket in AGING_BUCKETS}
    grand_total = ZERO

    documents = _documents(model, organization_id, end=as_of).select_related(party_attr)
    for document in documents.order_by("document_date"):
        outstanding = as_money(document.grand_total) - allocated.get(document.pk, ZERO)
        if outstanding <= ZERO:
            continue
        base_date = document.due_date or document.document_date
        bucket = _bucket_for(max((as_of - base_date).days, 0))
        party = getattr(document, party_attr)
        entry = parties.setdefault(
            party.pk,
            {
                "party_id": str(party.pk),
                "party_name": party.name,
                **{name: ZERO for name in AGING_BUCKETS},
                "total": ZERO,
            },
        )
        entry[bucket] += outstanding
        entry["total"] += outstanding
        bucket_totals[bucket] += outstanding
        grand_total += outstanding

    return {
        "as_of": as_of,
        "parties": sorted(parties.values(), key=lambda row: row["party_name"]),
        "bucket_totals": bucket_totals,
        "total": grand_total,
    }


def receivables_aging(organization_id, *, as_of: date | None = None) -> dict:
    """What customers owe, bucketed by how long it has been outstanding."""
    return _aging(
        organization_id, model=SalesInvoice, allocated_field="invoice", party_attr="customer", as_of=as_of
    )


def payables_aging(organization_id, *, as_of: date | None = None) -> dict:
    """What the organization owes suppliers, bucketed the same way."""
    return _aging(
        organization_id, model=PurchaseBill, allocated_field="bill", party_attr="supplier", as_of=as_of
    )


# --- Party statement ------------------------------------------------------------


def party_statement(
    organization_id,
    *,
    party,
    date_from: date | None = None,
    date_to: date | None = None,
) -> dict:
    """A running account for one customer or supplier, built from its documents.

    A customer's account grows on invoices and shrinks on credit notes and receipts; a
    supplier's grows on bills and shrinks on debit notes and payments. ``closing_balance``
    is debit-minus-credit, so a positive figure is receivable and a negative one payable.
    """
    oid = _as_uuid(organization_id)
    is_customer = party.__class__.__name__ == "Customer"
    party_type = "CUSTOMER" if is_customer else "SUPPLIER"
    party_attr = "customer" if is_customer else "supplier"

    if is_customer:
        invoice_model, note_model = SalesInvoice, CreditNote
        payment_type = "RECEIPT"
        invoice_kind, note_kind = "INVOICE", "CREDIT_NOTE"
    else:
        invoice_model, note_model = PurchaseBill, DebitNote
        payment_type = "PAYMENT"
        invoice_kind, note_kind = "BILL", "DEBIT_NOTE"

    rows: list[dict] = []
    invoices = invoice_model.all_objects.filter(
        organization_id=oid, status__in=POSTED_DOCUMENT_STATUSES, **{party_attr: party.pk}
    )
    notes = note_model.all_objects.filter(
        organization_id=oid, status__in=POSTED_DOCUMENT_STATUSES, **{party_attr: party.pk}
    )
    payments = Payment.all_objects.filter(
        organization_id=oid,
        payment_type=payment_type,
        status=DocumentStatus.POSTED,
        **{party_attr: party.pk},
    )

    for document in invoices:
        rows.append(
            _statement_row(
                document.document_date,
                invoice_kind,
                document,
                debit=document.grand_total if is_customer else ZERO,
                credit=ZERO if is_customer else document.grand_total,
                due=document.due_date,
            )
        )
    for document in notes:
        rows.append(
            _statement_row(
                document.document_date,
                note_kind,
                document,
                debit=ZERO if is_customer else document.grand_total,
                credit=document.grand_total if is_customer else ZERO,
            )
        )
    for payment in payments:
        rows.append(
            _statement_row(
                payment.payment_date,
                payment_type,
                payment,
                debit=ZERO if is_customer else payment.amount,
                credit=payment.amount if is_customer else ZERO,
            )
        )
    rows.sort(key=lambda row: (row["date"], row["number"]))

    opening = ZERO
    for row in rows:
        if date_from is not None and row["date"] < date_from:
            opening += row["debit"] - row["credit"]

    running = opening
    window: list[dict] = []
    total_debit = ZERO
    total_credit = ZERO
    for row in rows:
        if date_from is not None and row["date"] < date_from:
            continue
        if date_to is not None and row["date"] > date_to:
            continue
        running += row["debit"] - row["credit"]
        total_debit += row["debit"]
        total_credit += row["credit"]
        window.append({**row, "balance": running})

    return {
        "party_type": party_type,
        "party_id": str(party.pk),
        "party_name": party.name,
        "date_from": date_from,
        "date_to": date_to,
        "opening_balance": opening,
        "rows": window,
        "total_debit": total_debit,
        "total_credit": total_credit,
        "closing_balance": opening + total_debit - total_credit,
    }


def _statement_row(on_date, kind: str, document, *, debit, credit, due=None) -> dict:
    return {
        "date": on_date,
        "kind": kind,
        "document_id": str(document.pk),
        "number": document.number,
        "due_date": due,
        "debit": as_money(debit),
        "credit": as_money(credit),
    }


# --- GST returns ----------------------------------------------------------------


def _tax_sum(queryset) -> dict:
    aggregate = queryset.aggregate(
        taxable_value=Sum("taxable_value"),
        cgst=Sum("cgst_total"),
        sgst=Sum("sgst_total"),
        igst=Sum("igst_total"),
        cess=Sum("cess_total"),
        grand_total=Sum("grand_total"),
    )
    return {key: _amount(value) for key, value in aggregate.items()}


def _difference(left: dict, right: dict) -> dict:
    return {key: left[key] - right[key] for key in left}


def gst_summary(organization_id, *, start: date | None = None, end: date | None = None) -> dict:
    """Output tax less input tax credit for a period, the GSTR-3B headline.

    Outward is invoices net of credit notes; inward is ITC-eligible bills net of debit
    notes. Both nets are per tax head, so the figure ties back to the ledger's GST
    control accounts.
    """
    outward = _difference(
        _tax_sum(_documents(SalesInvoice, organization_id, start=start, end=end)),
        _tax_sum(_documents(CreditNote, organization_id, start=start, end=end)),
    )
    inward = _difference(
        _tax_sum(_documents(PurchaseBill, organization_id, start=start, end=end).filter(itc_eligible=True)),
        _tax_sum(_documents(DebitNote, organization_id, start=start, end=end)),
    )

    outward["tax_total"] = outward["cgst"] + outward["sgst"] + outward["igst"] + outward["cess"]
    inward["tax_total"] = inward["cgst"] + inward["sgst"] + inward["igst"] + inward["cess"]

    return {
        "start": start,
        "end": end,
        "outward": outward,
        "inward_itc": inward,
        "net_tax_payable": outward["tax_total"] - inward["tax_total"],
    }


def gstr1(organization_id, *, start: date | None = None, end: date | None = None) -> dict:
    """GSTR-1 projections: B2B invoices, B2B credit notes, rate-wise and HSN summaries."""
    invoices = _documents(SalesInvoice, organization_id, start=start, end=end).select_related("customer")
    notes = _documents(CreditNote, organization_id, start=start, end=end).select_related("customer")

    b2b = [_gstr_line(document) for document in invoices.order_by("document_date", "number")]
    b2b_notes = [_gstr_line(document) for document in notes.order_by("document_date", "number")]

    return {
        "start": start,
        "end": end,
        "b2b": b2b,
        "b2b_totals": _gstr_totals(b2b),
        "b2b_credit_notes": b2b_notes,
        "b2b_credit_note_totals": _gstr_totals(b2b_notes),
        "rate_wise": _sales_line_grouping(organization_id, start=start, end=end, key="tax_rate__total_rate"),
        "hsn_summary": _sales_line_grouping(
            organization_id, start=start, end=end, key="hsn_code", include_quantity=True
        ),
    }


def gstr3b(organization_id, *, start: date | None = None, end: date | None = None) -> dict:
    """The GSTR-3B shape: 3.1 outward supplies, 4 ITC available, and the net payable."""
    outward = _difference(
        _tax_sum(_documents(SalesInvoice, organization_id, start=start, end=end)),
        _tax_sum(_documents(CreditNote, organization_id, start=start, end=end)),
    )
    itc = _difference(
        _tax_sum(_documents(PurchaseBill, organization_id, start=start, end=end).filter(itc_eligible=True)),
        _tax_sum(_documents(DebitNote, organization_id, start=start, end=end)),
    )

    payable = {
        "igst": outward["igst"] - itc["igst"],
        "cgst": outward["cgst"] - itc["cgst"],
        "sgst": outward["sgst"] - itc["sgst"],
        "cess": outward["cess"] - itc["cess"],
    }
    payable["total"] = payable["igst"] + payable["cgst"] + payable["sgst"] + payable["cess"]

    return {
        "start": start,
        "end": end,
        "outward_taxable_supplies": {
            "taxable_value": outward["taxable_value"],
            "igst": outward["igst"],
            "cgst": outward["cgst"],
            "sgst": outward["sgst"],
            "cess": outward["cess"],
        },
        "itc_available": {
            "igst": itc["igst"],
            "cgst": itc["cgst"],
            "sgst": itc["sgst"],
            "cess": itc["cess"],
        },
        "tax_payable": payable,
    }


def _gstr_line(document) -> dict:
    customer = document.customer
    return {
        "invoice_number": document.number,
        "invoice_date": document.document_date,
        "party_gstin": getattr(customer, "gstin", "") or "",
        "party_name": customer.name,
        "place_of_supply": document.place_of_supply,
        "supply_type": document.supply_type,
        "invoice_value": document.grand_total,
        "taxable_value": document.taxable_value,
        "cgst": document.cgst_total,
        "sgst": document.sgst_total,
        "igst": document.igst_total,
        "cess": document.cess_total,
    }


def _gstr_totals(lines: list[dict]) -> dict:
    fields = ("invoice_value", "taxable_value", "cgst", "sgst", "igst", "cess")
    return {field: sum((line[field] for line in lines), ZERO) for field in fields}


def _sales_line_grouping(organization_id, *, start, end, key, include_quantity=False) -> list[dict]:
    """Aggregate posted sales-invoice lines by ``key`` (a GST rate or an HSN code)."""
    lines = SalesInvoiceLine.all_objects.filter(
        organization_id=_as_uuid(organization_id),
        invoice__status__in=POSTED_DOCUMENT_STATUSES,
    )
    if start is not None:
        lines = lines.filter(invoice__document_date__gte=start)
    if end is not None:
        lines = lines.filter(invoice__document_date__lte=end)

    rows = (
        lines.values(key)
        .annotate(
            taxable_value=Sum("taxable_value"),
            cgst=Sum("cgst"),
            sgst=Sum("sgst"),
            igst=Sum("igst"),
            cess=Sum("cess"),
            quantity=Sum("quantity"),
        )
        .order_by(key)
    )

    grouped: list[dict] = []
    for row in rows:
        entry = {
            "key": row[key],
            "taxable_value": _amount(row["taxable_value"]),
            "cgst": _amount(row["cgst"]),
            "sgst": _amount(row["sgst"]),
            "igst": _amount(row["igst"]),
            "cess": _amount(row["cess"]),
        }
        if include_quantity:
            entry["quantity"] = _amount(row["quantity"])
        grouped.append(entry)
    return grouped
