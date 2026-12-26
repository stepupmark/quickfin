"""Sales document PDF rendering.

One layout serves both sales documents (an invoice and a credit note are the same
document with opposite signs), so the builder takes the document and renders whatever
it finds. ``purchasing`` imports this too, which keeps the printed layout of an invoice
and a bill identical instead of drifting apart.
"""

from __future__ import annotations

from typing import Any, Iterable, Sequence

from apps.core.documents import Raw, render_pdf


def _address_block(party) -> str:
    from xml.sax.saxutils import escape

    parts = [
        escape(getattr(party, "billing_address", "") or ""),
        f"State code: {escape(party.display_state_code or '-')}",
    ]
    if getattr(party, "gstin", None):
        parts.insert(1, f"GSTIN: {escape(party.gstin)}")
    return "<br/>".join(part for part in parts if part)


def render_document_pdf(
    *,
    title: str,
    organization,
    party,
    document,
    extra_rows: Iterable[Sequence[Any]] = (),
) -> bytes:
    """Render a GST document (tax invoice, credit note, bill, debit note) as a PDF."""
    from xml.sax.saxutils import escape

    sections: list[tuple[str, Any]] = [
        ("text", Raw(f"<b>{escape(organization.name)}</b>")),
    ]
    if organization.gstin:
        sections.append(("text", f"GSTIN: {organization.gstin}"))
    if organization.state_code:
        sections.append(("text", f"State code: {organization.state_code}"))
    sections.append(("spacer", 3))

    sections.append(
        (
            "table",
            (
                ["Bill to", "Document"],
                [
                    [
                        Raw(f"<b>{escape(party.name)}</b><br/>{_address_block(party)}"),
                        Raw(
                            f"<b>{escape(document.number)}</b><br/>Date: {document.document_date}"
                            f"<br/>Due: {document.due_date or '-'}"
                            f"<br/>Place of supply: {escape(document.place_of_supply or '-')}"
                            f"<br/>Supply: {escape(document.supply_type)}"
                        ),
                    ],
                ]
                + [[label, value] for label, value in extra_rows],
            ),
        )
    )

    headers = ["#", "Item", "HSN/SAC", "Qty", "Rate", "Discount", "Taxable", "CGST", "SGST", "IGST", "Total"]
    rows = []
    for line in document.lines.all():
        rows.append(
            [
                line.line_no,
                line.item_name,
                line.hsn_code or "-",
                f"{line.quantity} {line.uom}".strip(),
                line.unit_price,
                line.discount,
                line.taxable_value,
                line.cgst,
                line.sgst,
                line.igst,
                line.line_total,
            ]
        )
    sections.append(("table", (headers, rows)))

    totals_rows = [
        ["Taxable value", document.taxable_value],
    ]
    for label, value in (
        ("CGST", document.cgst_total),
        ("SGST", document.sgst_total),
        ("IGST", document.igst_total),
        ("Cess", document.cess_total),
        ("Round off", document.round_off),
    ):
        if value:
            totals_rows.append([label, value])
    totals_rows.append(["Grand total", document.grand_total])
    sections.append(("table", (["Summary", "Amount"], totals_rows)))

    if document.amount_in_words:
        sections.append(("text", f"Amount in words: {document.amount_in_words}"))
    if document.narration:
        sections.append(("text", f"Notes: {document.narration}"))
    if document.terms:
        sections.append(("text", f"Terms: {document.terms}"))

    settings = getattr(organization, "settings", None)
    if settings is not None:
        if settings.bank_details:
            from xml.sax.saxutils import escape

            bank = escape(settings.bank_details).replace("\n", "<br/>")
            sections.append(("text", Raw(f"<b>Bank details</b><br/>{bank}")))
        if settings.invoice_footer:
            sections.append(("text", settings.invoice_footer))

    return render_pdf(title=title, sections=sections)


__all__ = ["render_document_pdf"]
