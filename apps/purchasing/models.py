"""Purchasing documents: bills and debit notes.

The mirror image of ``sales``: where an invoice raises a receivable and collects output
tax, a bill raises a payable and claims input tax credit. The shape is the same, so the
shared fields live on the abstract ``PurchaseDocument`` / ``PurchaseDocumentLine`` bases
and the concrete models add only what differs.

Nothing here writes to the ledger. Posting turns these facts into a journal entry through
the Phase 1 engine, which is what makes balance checking, immutability, period locking and
audit apply here for free.

Two flags on a bill change the posting recipe without changing the model:
``itc_eligible`` (false capitalises the tax into the expense instead of claiming credit)
and ``reverse_charge`` (true self-assesses the tax: input credit and output liability both).
"""

from __future__ import annotations

from django.db import models

from apps.core.constants import DocumentStatus, SupplyType
from apps.core.managers import AllObjectsManager, TenantManager
from apps.core.models import TenantScopedModel


class PurchaseDocument(TenantScopedModel):
    """Fields a purchase bill and a debit note have in common."""

    number = models.CharField(max_length=32)
    document_date = models.DateField()
    due_date = models.DateField(null=True, blank=True)
    supplier = models.ForeignKey(
        "parties.Supplier", on_delete=models.PROTECT, related_name="+"
    )
    supplier_bill_no = models.CharField(
        max_length=64,
        blank=True,
        default="",
        help_text="The supplier's own invoice number, kept for reconciliation.",
    )
    supplier_bill_date = models.DateField(null=True, blank=True)
    place_of_supply = models.CharField(
        max_length=2,
        blank=True,
        default="",
        help_text="GST state code of the supply. Defaults to the supplier's state.",
    )
    supply_type = models.CharField(
        max_length=16, choices=SupplyType.choices, default=SupplyType.INTRA_STATE
    )
    reference = models.CharField(max_length=64, blank=True, default="")
    narration = models.TextField(blank=True, default="")
    terms = models.TextField(blank=True, default="")

    itc_eligible = models.BooleanField(
        default=True,
        help_text="False capitalises the tax into the expense instead of claiming credit.",
    )
    reverse_charge = models.BooleanField(
        default=False,
        help_text="True self-assesses the tax: input credit and output liability both.",
    )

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


class PurchaseDocumentLine(TenantScopedModel):
    """One line of a purchase document, with the tax already computed and frozen."""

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

    expense_account = models.ForeignKey(
        "ledger.Account",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
        help_text="Overrides the default Purchases account for this line.",
    )

    objects = TenantManager()
    all_objects = AllObjectsManager()

    class Meta:
        abstract = True

    def __str__(self) -> str:  # pragma: no cover - debugging aid
        return self.item_name


class PurchaseBill(PurchaseDocument):
    """A supplier bill that creates a payable and claims input tax credit."""

    class Meta:
        db_table = "purchasing_bill"
        ordering = ["-document_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "number"], name="uniq_purchase_bill_org_number"
            ),
            models.UniqueConstraint(
                fields=["organization", "supplier", "supplier_bill_no"],
                condition=~models.Q(supplier_bill_no=""),
                name="uniq_purchase_bill_supplier_ref",
            ),
            models.CheckConstraint(
                condition=models.Q(grand_total__gte=0), name="purchase_bill_total_non_negative"
            ),
        ]
        indexes = [
            models.Index(
                fields=["organization", "document_date"], name="purch_bill_org_date_idx"
            ),
            models.Index(fields=["organization", "status"], name="purch_bill_org_status_idx"),
            models.Index(
                fields=["organization", "supplier"], name="purch_bill_org_supplier_idx"
            ),
        ]


class PurchaseBillLine(PurchaseDocumentLine):
    bill = models.ForeignKey(PurchaseBill, on_delete=models.CASCADE, related_name="lines")

    class Meta:
        db_table = "purchasing_bill_line"
        ordering = ["bill", "line_no"]
        constraints = [
            models.UniqueConstraint(
                fields=["bill", "line_no"], name="uniq_purchase_bill_line_no"
            ),
        ]


class DebitNote(PurchaseDocument):
    """A purchase return / rate revision, optionally raised against a bill."""

    against_bill = models.ForeignKey(
        PurchaseBill,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="debit_notes",
        help_text="Blank for a standalone debit note.",
    )

    class Meta:
        db_table = "purchasing_debit_note"
        ordering = ["-document_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "number"], name="uniq_debit_note_org_number"
            ),
            models.CheckConstraint(
                condition=models.Q(grand_total__gte=0), name="debit_note_total_non_negative"
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "document_date"], name="debit_note_org_date_idx"),
            models.Index(fields=["organization", "status"], name="debit_note_org_status_idx"),
        ]


class DebitNoteLine(PurchaseDocumentLine):
    debit_note = models.ForeignKey(DebitNote, on_delete=models.CASCADE, related_name="lines")

    class Meta:
        db_table = "purchasing_debit_note_line"
        ordering = ["debit_note", "line_no"]
        constraints = [
            models.UniqueConstraint(
                fields=["debit_note", "line_no"], name="uniq_debit_note_line_no"
            ),
        ]
