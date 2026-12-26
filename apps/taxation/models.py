"""GST masters: tax rates with component splits, and HSN/SAC codes.

Rates are per organization and effective-dated. A rate is never mutated into a new
value - closing one and opening another preserves the history an assessment needs,
which is why ``effective_from`` / ``effective_to`` exist.
"""

from __future__ import annotations

from django.db import models

from apps.core.managers import AllObjectsManager, TenantManager
from apps.core.models import TenantSoftDeleteModel
from apps.taxation.constants import CODE_TYPES


class TaxRate(TenantSoftDeleteModel):
    """A GST rate, broken into the components a return has to report separately."""

    name = models.CharField(max_length=64)
    total_rate = models.DecimalField(
        max_digits=5, decimal_places=2, help_text="Combined rate, e.g. 18.00 for GST 18%."
    )
    cgst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    sgst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    igst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    cess_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    effective_from = models.DateField(
        null=True, blank=True, help_text="Blank means the rate has always applied."
    )
    effective_to = models.DateField(
        null=True, blank=True, help_text="Blank means the rate still applies."
    )
    is_active = models.BooleanField(default=True)

    objects = TenantManager()
    all_objects = AllObjectsManager()

    class Meta:
        db_table = "taxation_tax_rate"
        ordering = ["total_rate", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "name"], name="uniq_tax_rate_org_name"
            ),
            models.CheckConstraint(
                condition=models.Q(total_rate__gte=0)
                & models.Q(cgst_rate__gte=0)
                & models.Q(sgst_rate__gte=0)
                & models.Q(igst_rate__gte=0)
                & models.Q(cess_rate__gte=0),
                name="tax_rate_non_negative",
            ),
        ]
        indexes = [
            models.Index(
                fields=["organization", "is_active"], name="tax_rate_org_active_idx"
            ),
        ]

    def __str__(self) -> str:  # pragma: no cover - debugging aid
        return self.name

    def covers(self, on_date) -> bool:
        """Whether this rate applies on ``on_date``; blank bounds are unbounded."""
        if on_date is None:
            return True
        if self.effective_from is not None and on_date < self.effective_from:
            return False
        if self.effective_to is not None and on_date > self.effective_to:
            return False
        return True


class HSNCode(TenantSoftDeleteModel):
    """An HSN (goods) or SAC (services) code, with the rate it usually carries."""

    code = models.CharField(max_length=8, help_text="HSN for goods, SAC for services.")
    code_type = models.CharField(max_length=8, choices=[(c, c.title()) for c in CODE_TYPES])
    description = models.CharField(max_length=255, blank=True, default="")
    default_tax_rate = models.ForeignKey(
        TaxRate,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="hsn_codes",
        help_text="Pre-selects the rate on a document line that uses this code.",
    )
    is_active = models.BooleanField(default=True)

    objects = TenantManager()
    all_objects = AllObjectsManager()

    class Meta:
        db_table = "taxation_hsn_code"
        ordering = ["code"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "code"], name="uniq_hsn_org_code"
            ),
        ]

    def __str__(self) -> str:  # pragma: no cover - debugging aid
        return f"{self.code} {self.description}".strip()
