"""Organizations, financial years and the accounting periods that gate posting."""

from __future__ import annotations

from django.db import models

from apps.core.managers import AllObjectsManager, AliveManager, TenantManager
from apps.core.models import (
    BaseModel,
    SoftDeleteBaseModel,
    TenantScopedModel,
)

GSTIN_REGEX = r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$"


class OrganizationType(models.TextChoices):
    CA_FIRM = "CA_FIRM", "CA firm workspace"
    CLIENT = "CLIENT", "Client organization"
    STANDALONE = "STANDALONE", "Standalone business"


class Organization(SoftDeleteBaseModel):
    """A tenant boundary.

    A CA firm workspace owns one or more ``CLIENT`` organizations; a standalone
    business is its own tenant. Every ledger table hangs off this row.
    """

    name = models.CharField(max_length=255)
    legal_name = models.CharField(max_length=255, blank=True, default="")
    slug = models.SlugField(max_length=80, unique=True)
    organization_type = models.CharField(
        max_length=16,
        choices=OrganizationType.choices,
        default=OrganizationType.STANDALONE,
    )
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="client_organizations",
    )
    base_currency = models.CharField(max_length=3, default="INR")
    country_code = models.CharField(max_length=2, default="IN")
    state_code = models.CharField(
        max_length=2,
        blank=True,
        default="",
        help_text="GST state code; drives intra-state vs inter-state tax split.",
    )
    gstin = models.CharField(max_length=15, null=True, blank=True)
    pan = models.CharField(max_length=10, blank=True, default="")
    timezone = models.CharField(max_length=64, default="Asia/Kolkata")
    is_active = models.BooleanField(default=True)

    objects = AliveManager()
    all_objects = AllObjectsManager()

    class Meta:
        db_table = "tenants_organization"
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(organization_type="CA_FIRM")
                | models.Q(parent__isnull=False)
                | models.Q(organization_type="STANDALONE"),
                name="client_org_requires_parent",
            ),
            models.CheckConstraint(
                condition=models.Q(gstin__isnull=True) | models.Q(gstin__regex=GSTIN_REGEX),
                name="organization_gstin_format",
            ),
            models.UniqueConstraint(
                fields=["gstin"],
                condition=models.Q(gstin__isnull=False),
                name="uniq_organization_gstin",
            ),
        ]

    def __str__(self) -> str:  # pragma: no cover - debugging aid
        return self.name

    @property
    def is_ca_firm(self) -> bool:
        return self.organization_type == OrganizationType.CA_FIRM


class FinancialYear(TenantScopedModel):
    """An accounting year, e.g. ``FY 2025-26`` (1 April - 31 March in India)."""

    name = models.CharField(max_length=32)
    start_date = models.DateField()
    end_date = models.DateField()
    is_closed = models.BooleanField(default=False)
    closed_at = models.DateTimeField(null=True, blank=True)

    objects = TenantManager()
    all_objects = AllObjectsManager()

    class Meta:
        db_table = "tenants_financial_year"
        ordering = ["-start_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "start_date"],
                name="uniq_financial_year_org_start",
            ),
            models.CheckConstraint(
                condition=models.Q(start_date__lt=models.F("end_date")),
                name="financial_year_start_before_end",
            ),
        ]

    def __str__(self) -> str:  # pragma: no cover - debugging aid
        return self.name

    def contains(self, on_date) -> bool:
        return self.start_date <= on_date <= self.end_date


class PeriodStatus(models.TextChoices):
    OPEN = "OPEN", "Open"
    SOFT_LOCKED = "SOFT_LOCKED", "Soft locked"
    LOCKED = "LOCKED", "Locked"
    CLOSED = "CLOSED", "Closed"


#: Statuses that forbid new postings, reversals or edits.
BLOCKING_PERIOD_STATUSES = frozenset({PeriodStatus.LOCKED, PeriodStatus.CLOSED})


class AccountingPeriod(TenantScopedModel):
    """A posting window (one month by default) inside a financial year.

    A database exclusion constraint guarantees periods never overlap for the same
    organization, so any date maps to at most one period - which is what makes
    period locking enforceable rather than advisory.
    """

    financial_year = models.ForeignKey(
        FinancialYear, on_delete=models.CASCADE, related_name="periods"
    )
    name = models.CharField(max_length=32)
    period_start = models.DateField()
    period_end = models.DateField()
    status = models.CharField(
        max_length=16, choices=PeriodStatus.choices, default=PeriodStatus.OPEN
    )
    locked_at = models.DateTimeField(null=True, blank=True)
    locked_by = models.ForeignKey(
        "accounts_rbac.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    objects = TenantManager()
    all_objects = AllObjectsManager()

    class Meta:
        db_table = "tenants_accounting_period"
        ordering = ["period_start"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "period_start", "period_end"],
                name="uniq_period_org_range",
            ),
            models.CheckConstraint(
                condition=models.Q(period_start__lte=models.F("period_end")),
                name="period_start_before_end",
            ),
        ]

    def __str__(self) -> str:  # pragma: no cover - debugging aid
        return f"{self.name} ({self.status})"

    @property
    def is_open_for_posting(self) -> bool:
        return self.status not in BLOCKING_PERIOD_STATUSES


class OrganizationSettings(BaseModel):
    """Per-organization behaviour switches.

    Kept separate from ``Organization`` so configuration churn never bumps the row
    that every foreign key points at.
    """

    organization = models.OneToOneField(
        Organization, on_delete=models.CASCADE, related_name="settings"
    )
    require_idempotency_key = models.BooleanField(default=True)
    auto_post_invoices = models.BooleanField(default=False)
    default_payment_terms_days = models.PositiveSmallIntegerField(default=30)

    # --- Document presentation ---------------------------------------------------
    # Document *numbering* is not configured here: every series lives in
    # ``ledger.NumberSeries`` (prefix + next number, editable in the admin), so there is
    # exactly one place that owns numbering and it is allocated under a row lock.
    invoice_title = models.CharField(max_length=64, default="TAX INVOICE")
    invoice_terms = models.TextField(
        blank=True, default="", help_text="Printed at the foot of every invoice."
    )
    invoice_footer = models.CharField(max_length=255, blank=True, default="")
    bank_details = models.TextField(
        blank=True, default="", help_text="Payee bank block printed on invoices."
    )
    logo_url = models.URLField(
        blank=True, default="", help_text="Public URL of the organization logo."
    )

    # --- Document rules ----------------------------------------------------------
    allow_credit_note_exceeding_invoice = models.BooleanField(
        default=False,
        help_text="Permit a credit note larger than the invoice it is raised against.",
    )

    class Meta:
        db_table = "tenants_organization_settings"

    def __str__(self) -> str:  # pragma: no cover - debugging aid
        return f"Settings for {self.organization_id}"
