"""Payments: receipts, payments and the allocations that settle documents.

A payment is money moving; an allocation says which invoice or bill that money settled.
Splitting them is what makes *"which invoices are still unpaid?"* answerable - the
question an aging report exists to answer.

Nothing here writes to the ledger except posting, which goes through the Phase 1 engine.
Allocation deliberately does **not** create journal lines: one payment is one journal
entry, and allocation only redistributes which documents that AR/AP movement belongs to.
"""

from __future__ import annotations

from django.db import models

from apps.core.constants import DocumentStatus
from apps.core.managers import AllObjectsManager, TenantManager
from apps.core.models import TenantScopedModel
from apps.payments.constants import PaymentMode, PaymentType


class Payment(TenantScopedModel):
    """Money in (a receipt) or money out (a payment), settling customer/supplier dues."""

    number = models.CharField(max_length=32)
    payment_type = models.CharField(max_length=16, choices=PaymentType.choices)
    customer = models.ForeignKey(
        "parties.Customer", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    supplier = models.ForeignKey(
        "parties.Supplier", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    payment_date = models.DateField()
    mode = models.CharField(max_length=16, choices=PaymentMode.choices, default=PaymentMode.BANK)
    bank_account = models.ForeignKey(
        "ledger.Account",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
        help_text="Cash or bank account the money moves through.",
    )
    instrument_no = models.CharField(max_length=64, blank=True, default="")
    reference = models.CharField(max_length=64, blank=True, default="")

    amount = models.DecimalField(max_digits=19, decimal_places=4, default=0)
    unallocated_amount = models.DecimalField(max_digits=19, decimal_places=4, default=0)
    narration = models.TextField(blank=True, default="")

    status = models.CharField(
        max_length=16, choices=DocumentStatus.choices, default=DocumentStatus.DRAFT
    )
    journal_entry = models.ForeignKey(
        "ledger.JournalEntry",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
        help_text="The posted voucher carrying this movement into the ledger.",
    )
    posted_at = models.DateTimeField(null=True, blank=True)
    posted_by = models.ForeignKey(
        "accounts_rbac.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    is_reversed = models.BooleanField(default=False)

    objects = TenantManager()
    all_objects = AllObjectsManager()

    class Meta:
        db_table = "payments_payment"
        ordering = ["-payment_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "number"], name="uniq_payment_org_number"
            ),
            models.CheckConstraint(
                condition=models.Q(amount__gte=0), name="payment_amount_non_negative"
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(payment_type="RECEIPT", customer__isnull=False, supplier__isnull=True)
                    | models.Q(
                        payment_type="PAYMENT", supplier__isnull=False, customer__isnull=True
                    )
                ),
                name="payment_party_matches_type",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "payment_date"], name="payment_org_date_idx"),
            models.Index(fields=["organization", "status"], name="payment_org_status_idx"),
            models.Index(
                fields=["organization", "payment_type"], name="payment_org_type_idx"
            ),
        ]

    def __str__(self) -> str:  # pragma: no cover - debugging aid
        return self.number

    @property
    def party(self):
        """Whichever side of the party pair this payment is attached to."""
        return self.customer or self.supplier

    @property
    def is_draft(self) -> bool:
        return self.status == DocumentStatus.DRAFT

    @property
    def is_posted(self) -> bool:
        return self.status == DocumentStatus.POSTED

    @property
    def is_receipt(self) -> bool:
        return self.payment_type == "RECEIPT"


class PaymentAllocation(TenantScopedModel):
    """How much of one payment settled one invoice or bill."""

    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name="allocations")
    invoice = models.ForeignKey(
        "sales.SalesInvoice",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="allocations",
        help_text="Set when a receipt settles a sales invoice.",
    )
    bill = models.ForeignKey(
        "purchasing.PurchaseBill",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="allocations",
        help_text="Set when a payment settles a purchase bill.",
    )
    amount = models.DecimalField(max_digits=19, decimal_places=4)

    objects = TenantManager()
    all_objects = AllObjectsManager()

    class Meta:
        db_table = "payments_allocation"
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["payment", "invoice"],
                condition=models.Q(invoice__isnull=False),
                name="uniq_allocation_payment_invoice",
            ),
            models.UniqueConstraint(
                fields=["payment", "bill"],
                condition=models.Q(bill__isnull=False),
                name="uniq_allocation_payment_bill",
            ),
            models.CheckConstraint(
                condition=models.Q(amount__gt=0), name="allocation_amount_positive"
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(invoice__isnull=False, bill__isnull=True)
                    | models.Q(invoice__isnull=True, bill__isnull=False)
                ),
                name="allocation_one_document",
            ),
        ]

    def __str__(self) -> str:  # pragma: no cover - debugging aid
        document = self.invoice or self.bill
        return f"{self.payment.number} -> {document} ({self.amount})"

    @property
    def document(self):
        return self.invoice or self.bill
