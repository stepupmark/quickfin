"""Customer and supplier masters.

They are two tables rather than one ``Party`` table with a type flag. The overlap is
carried by the abstract ``PartyBase`` below, so the duplication that actually exists is
just the control-account FK: a customer points at the receivable control account, a
supplier at the payable one.

Both are soft-deletable: a posted invoice must keep resolving the party it was raised
against, years after that party stopped trading.
"""

from __future__ import annotations

from django.db import models

from apps.core.managers import AllObjectsManager, TenantManager
from apps.core.models import TenantSoftDeleteModel
from apps.parties.constants import DEFAULT_CREDIT_DAYS
from apps.tenants.models import GSTIN_REGEX


class PartyBase(TenantSoftDeleteModel):
    """Everything a customer and a supplier have in common."""

    name = models.CharField(max_length=255)
    legal_name = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Name exactly as it appears on the GST registration.",
    )
    gstin = models.CharField(
        max_length=15,
        null=True,
        blank=True,
        help_text="Blank for an unregistered (B2C) party.",
    )
    pan = models.CharField(max_length=10, blank=True, default="")
    state_code = models.CharField(
        max_length=2,
        blank=True,
        default="",
        help_text="GST state code. Required for a registered party; drives GST split.",
    )
    billing_address = models.TextField(blank=True, default="")
    shipping_address = models.TextField(blank=True, default="")
    email = models.EmailField(blank=True, default="")
    phone = models.CharField(max_length=20, blank=True, default="")
    credit_days = models.PositiveSmallIntegerField(default=DEFAULT_CREDIT_DAYS)
    opening_balance = models.DecimalField(
        max_digits=19,
        decimal_places=4,
        default=0,
        help_text=(
            "Migration figure carried over from a previous system. Informational: post "
            "an opening-balance journal to bring it into the ledger."
        ),
    )
    notes = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)

    objects = TenantManager()
    all_objects = AllObjectsManager()

    class Meta:
        abstract = True

    def __str__(self) -> str:  # pragma: no cover - debugging aid
        return self.name

    @property
    def is_gst_registered(self) -> bool:
        return bool(self.gstin)

    @property
    def display_state_code(self) -> str:
        return self.state_code or (self.gstin or "")[:2]


class Customer(PartyBase):
    """A buyer. Invoices debit their receivable control account."""

    receivable_account = models.ForeignKey(
        "ledger.Account",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
        help_text="Overrides the organization's default Accounts Receivable account.",
    )

    class Meta:
        db_table = "parties_customer"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "name"], name="uniq_customer_org_name"
            ),
            models.UniqueConstraint(
                fields=["organization", "gstin"],
                condition=models.Q(gstin__isnull=False) & ~models.Q(gstin=""),
                name="uniq_customer_org_gstin",
            ),
            models.CheckConstraint(
                condition=models.Q(gstin__isnull=True)
                | models.Q(gstin="")
                | models.Q(gstin__regex=GSTIN_REGEX),
                name="customer_gstin_format",
            ),
        ]
        indexes = [
            models.Index(
                fields=["organization", "is_active"], name="customer_org_active_idx"
            ),
        ]


class Supplier(PartyBase):
    """A seller. Bills credit their payable control account."""

    payable_account = models.ForeignKey(
        "ledger.Account",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
        help_text="Overrides the organization's default Accounts Payable account.",
    )

    class Meta:
        db_table = "parties_supplier"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "name"], name="uniq_supplier_org_name"
            ),
            models.UniqueConstraint(
                fields=["organization", "gstin"],
                condition=models.Q(gstin__isnull=False) & ~models.Q(gstin=""),
                name="uniq_supplier_org_gstin",
            ),
            models.CheckConstraint(
                condition=models.Q(gstin__isnull=True)
                | models.Q(gstin="")
                | models.Q(gstin__regex=GSTIN_REGEX),
                name="supplier_gstin_format",
            ),
        ]
        indexes = [
            models.Index(
                fields=["organization", "is_active"], name="supplier_org_active_idx"
            ),
        ]
