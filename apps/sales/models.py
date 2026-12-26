"""Sales documents: invoices and credit notes.

Both are the same document with opposite signs, so the shared fields live on the
abstract ``SalesDocument`` / ``SalesDocumentLine`` bases and the concrete models add
only what differs (a credit note names the invoice it corrects).

Nothing here writes to the ledger. A document is business facts; posting turns those
facts into a journal entry through the Phase 1 engine, which is what makes balance
checking, immutability, period locking and audit apply here for free.
"""

from __future__ import annotations

from django.db import models

from apps.core.constants import DocumentStatus, SupplyType
from apps.core.managers import AllObjectsManager, TenantManager
from apps.core.models import TenantScopedModel


class SalesDocument(TenantScopedModel):
    """Fields an invoice and a credit note have in common."""

    number = models.CharField(max_length=32)
    document_date = models.DateField()
    due_date = models.DateField(null=True, blank=True)
    customer = models.ForeignKey(
        "parties.Customer", on_delete=models.PROTECT, related_name="+"
    )
    place_of_supply = models.CharField(
        max_length=2,
        blank=True,
        default="",
        help_text="GST state code of the buyer. Defaults to the customer's state.",
    )
    supply_type = models.CharField(
        max_length=16, choices=SupplyType.choices, default=SupplyType.INTRA_STATE
    )
    reference = models.CharField(max_length=64, blank=True, default="")
    narration = models.TextField(blank=True, default="")
    terms = models.TextField(blank=True, default="")

    discount_total = models.DecimalField(max_digits=19, decimal_places=4, default=0)
    taxable_value = models.DecimalField(max_digits=19, decimal_places=4, default=0)
    cgst_total = models.DecimalField(max_digits=19, decimal_places=4, default=0)
    sgst_total = models.DecimalField(max_digits=19, decimal_places=4, default=0)
    igst_total = models.DecimalField(max_digits=19, decimal_places=4, default=0)
    cess_total = models.DecimalField(max_digits=19, decimal_places=4, default=0)
    round_off = models.DecimalField(max_digits=19, decimal_places=4, default=0)
    grand_total = models.DecimalField(max_digits=19, decimal_places=4, default=0)
    amount_in_words = models.CharField(max_length=255, blank=True, default="")

    status = models.CharField(
        max_length=16, choices=DocumentStatus.choices, default=DocumentStatus.DRAFT
    )
    journal_entry = models.ForeignKey(
        "ledger.JournalEntry",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
        help_text="The posted voucher carrying these facts into the ledger.",
    )
    posted_at = models.DateTimeField(null=True, blank=True)
    posted_by = models.ForeignKey(
        "accounts_rbac.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    is_reversed = models.BooleanField(default=False)

    objects = TenantManager()
    all_objects = AllObjectsManager()

    class Meta:
        abstract = True

    def __str__(self) -> str:  # pragma: no cover - debugging aid
        return self.number

    @property
    def is_draft(self) -> bool:
        return self.status == DocumentStatus.DRAFT

    @property
    def is_posted(self) -> bool:
        return self.status in {
            DocumentStatus.POSTED,
            DocumentStatus.PARTIALLY_PAID,
            DocumentStatus.PAID,
        }

    @property
    def tax_total(self):
        return self.cgst_total + self.sgst_total + self.igst_total + self.cess_total


class SalesDocumentLine(TenantScopedModel):
    """One line of a sales document, with the tax already computed and frozen."""

    line_no = models.PositiveIntegerField()
    item_name = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    hsn_code = models.CharField(max_length=8, blank=True, default="")
    quantity = models.DecimalField(max_digits=19, decimal_places=4, default=1)
    uom = models.CharField(max_length=16, blank=True, default="NOS")
    unit_price = models.DecimalField(max_digits=19, decimal_places=4, default=0)
    discount = models.DecimalField(max_digits=19, decimal_places=4, default=0)

    taxable_value = models.DecimalField(max_digits=19, decimal_places=4, default=0)
    tax_rate = models.ForeignKey(
        "taxation.TaxRate", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    cgst = models.DecimalField(max_digits=19, decimal_places=4, default=0)
    sgst = models.DecimalField(max_digits=19, decimal_places=4, default=0)
    igst = models.DecimalField(max_digits=19, decimal_places=4, default=0)
    cess = models.DecimalField(max_digits=19, decimal_places=4, default=0)
    line_total = models.DecimalField(max_digits=19, decimal_places=4, default=0)

    revenue_account = models.ForeignKey(
        "ledger.Account",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
        help_text="Overrides the default Sales account for this line.",
    )

    objects = TenantManager()
    all_objects = AllObjectsManager()

    class Meta:
        abstract = True

    def __str__(self) -> str:  # pragma: no cover - debugging aid
        return self.item_name


class SalesInvoice(SalesDocument):
    """A tax invoice raised on a customer."""

    class Meta:
        db_table = "sales_invoice"
        ordering = ["-document_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "number"], name="uniq_sales_invoice_org_number"
            ),
            models.CheckConstraint(
                condition=models.Q(grand_total__gte=0), name="sales_invoice_total_non_negative"
            ),
        ]
        indexes = [
            models.Index(
                fields=["organization", "document_date"], name="sales_inv_org_date_idx"
            ),
            models.Index(fields=["organization", "status"], name="sales_inv_org_status_idx"),
            models.Index(
                fields=["organization", "customer"], name="sales_inv_org_customer_idx"
            ),
        ]


class SalesInvoiceLine(SalesDocumentLine):
    invoice = models.ForeignKey(
        SalesInvoice, on_delete=models.CASCADE, related_name="lines"
    )

    class Meta:
        db_table = "sales_invoice_line"
        ordering = ["invoice", "line_no"]
        constraints = [
            models.UniqueConstraint(
                fields=["invoice", "line_no"], name="uniq_sales_invoice_line_no"
            ),
        ]


class CreditNote(SalesDocument):
    """A sales return / rate revision, optionally raised against an invoice."""

    against_invoice = models.ForeignKey(
        SalesInvoice,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="credit_notes",
        help_text="Blank for a standalone credit note.",
    )

    class Meta:
        db_table = "sales_credit_note"
        ordering = ["-document_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "number"], name="uniq_credit_note_org_number"
            ),
            models.CheckConstraint(
                condition=models.Q(grand_total__gte=0), name="credit_note_total_non_negative"
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "document_date"], name="credit_note_org_date_idx"),
            models.Index(fields=["organization", "status"], name="credit_note_org_status_idx"),
        ]


class CreditNoteLine(SalesDocumentLine):
    credit_note = models.ForeignKey(
        CreditNote, on_delete=models.CASCADE, related_name="lines"
    )

    class Meta:
        db_table = "sales_credit_note_line"
        ordering = ["credit_note", "line_no"]
        constraints = [
            models.UniqueConstraint(
                fields=["credit_note", "line_no"], name="uniq_credit_note_line_no"
            ),
        ]
