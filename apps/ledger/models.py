"""Ledger models: chart of accounts, journal entries and their lines.

Everything here is tenant-scoped and money is stored as ``Decimal(19, 4)``. The
double-entry invariant (debits equal credits) is enforced three times over:

1. in the service layer, so the API returns a clean ``400``;
2. by a deferrable constraint trigger at ``COMMIT``, so an unbalanced row can
   never reach a durable state;
3. by a ``BEFORE UPDATE/DELETE`` trigger that freezes posted entries, so a posted
   ledger can only be corrected by a reversal entry.
"""

from __future__ import annotations

from django.db import models

from apps.core.managers import AllObjectsManager, TenantManager
from apps.core.models import TenantScopedModel, TenantSoftDeleteModel
from apps.ledger.constants import (
    POST_TRANSITION_FIELDS,
    AccountType,
    EntryStatus,
    VoucherType,
    normal_balance,
)


class Account(TenantSoftDeleteModel):
    """A node in an organization's chart of accounts.

    ``is_group`` accounts are headings only - postings must target a leaf, which is
    what keeps P&L and balance-sheet roll-ups unambiguous.
    """

    code = models.CharField(max_length=20)
    name = models.CharField(max_length=255)
    account_type = models.CharField(max_length=16, choices=AccountType.choices)
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="children",
    )
    is_group = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    system_key = models.CharField(
        max_length=32,
        blank=True,
        default="",
        help_text="Stable handle for well-known accounts, e.g. AR, AP, SALES.",
    )
    description = models.TextField(blank=True, default="")
    currency = models.CharField(
        max_length=3,
        blank=True,
        default="",
        help_text="Blank means the organization's base currency.",
    )

    objects = TenantManager()
    all_objects = AllObjectsManager()

    class Meta:
        db_table = "ledger_account"
        ordering = ["code"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "code"], name="uniq_account_org_code"
            ),
            models.UniqueConstraint(
                fields=["organization", "system_key"],
                condition=models.Q(system_key__gt=""),
                name="uniq_account_org_system_key",
            ),
        ]
        indexes = [
            models.Index(
                fields=["organization", "account_type"], name="account_org_type_idx"
            ),
        ]

    def __str__(self) -> str:  # pragma: no cover - debugging aid
        return f"{self.code} {self.name}"

    @property
    def normal_balance(self) -> str:
        return normal_balance(self.account_type)

    @property
    def is_postable(self) -> bool:
        return not self.is_group


class JournalEntry(TenantScopedModel):
    """A balanced voucher. Once ``POSTED`` it is frozen; corrections use reversals."""

    entry_number = models.CharField(max_length=32)
    entry_date = models.DateField()
    posting_date = models.DateField(null=True, blank=True)
    voucher_type = models.CharField(
        max_length=16, choices=VoucherType.choices, default=VoucherType.JOURNAL
    )
    status = models.CharField(
        max_length=16, choices=EntryStatus.choices, default=EntryStatus.DRAFT
    )
    narration = models.TextField(blank=True, default="")
    reference = models.CharField(max_length=64, blank=True, default="")
    currency = models.CharField(max_length=3, blank=True, default="")

    total_debit = models.DecimalField(max_digits=19, decimal_places=4, default=0)
    total_credit = models.DecimalField(max_digits=19, decimal_places=4, default=0)

    posted_at = models.DateTimeField(null=True, blank=True)
    posted_by = models.ForeignKey(
        "accounts_rbac.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_by = models.ForeignKey(
        "accounts_rbac.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    #: Set on the *reversing* entry only. The original is never touched, so the
    #: posted ledger stays immutable while the reversal link remains queryable.
    reversal_of = models.OneToOneField(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="reversal",
    )

    objects = TenantManager()
    all_objects = AllObjectsManager()

    class Meta:
        db_table = "ledger_journal_entry"
        ordering = ["-entry_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "entry_number"],
                name="uniq_entry_org_number",
            ),
            models.CheckConstraint(
                condition=models.Q(total_debit__gte=0) & models.Q(total_credit__gte=0),
                name="entry_totals_non_negative",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "entry_date"], name="entry_org_date_idx"),
            models.Index(fields=["organization", "status"], name="entry_org_status_idx"),
            models.Index(
                fields=["organization", "voucher_type"], name="entry_org_voucher_idx"
            ),
        ]

    def __str__(self) -> str:  # pragma: no cover - debugging aid
        return f"{self.entry_number} ({self.get_voucher_type_display()})"

    @property
    def is_posted(self) -> bool:
        return self.status == EntryStatus.POSTED

    def save(self, *args, **kwargs):  # type: ignore[override]
        """Freeze posted entries at the ORM level.

        A stored ``POSTED`` row may never be saved again. A stored ``DRAFT`` row may
        only be saved as the one-way posting transition, which touches exactly the
        post-transition fields. Anything else is a bug, not a feature.
        """
        if not self._state.adding:
            if self._stored_status() == EntryStatus.POSTED:
                raise PermissionError(
                    "A posted journal entry is immutable. Reverse it instead."
                )
            if self.status != EntryStatus.DRAFT:
                update_fields = kwargs.get("update_fields")
                if update_fields is None or not set(update_fields) <= POST_TRANSITION_FIELDS:
                    raise PermissionError(
                        "Only the posting transition may change a stored draft entry."
                    )
        return super().save(*args, **kwargs)

    def _stored_status(self) -> str | None:
        """The status currently in the database (bypasses any instance staleness)."""
        return (
            type(self)
            .all_objects.filter(pk=self.pk)
            .values_list("status", flat=True)
            .first()
        )

    def delete(self, *args, **kwargs):  # type: ignore[override]
        if self._stored_status() == EntryStatus.POSTED or self.status == EntryStatus.POSTED:
            raise PermissionError("A posted journal entry cannot be deleted. Reverse it.")
        return super().delete(*args, **kwargs)


class JournalLine(TenantScopedModel):
    """One side of a double entry.

    ``organization`` is denormalised from the entry so that every report query can
    filter by tenant without a join.
    """

    entry = models.ForeignKey(
        JournalEntry, on_delete=models.CASCADE, related_name="lines"
    )
    line_no = models.PositiveIntegerField()
    account = models.ForeignKey(
        Account, on_delete=models.PROTECT, related_name="journal_lines"
    )
    debit = models.DecimalField(max_digits=19, decimal_places=4, default=0)
    credit = models.DecimalField(max_digits=19, decimal_places=4, default=0)
    description = models.CharField(max_length=255, blank=True, default="")

    objects = TenantManager()
    all_objects = AllObjectsManager()

    class Meta:
        db_table = "ledger_journal_line"
        ordering = ["entry", "line_no"]
        constraints = [
            models.UniqueConstraint(
                fields=["entry", "line_no"], name="uniq_line_entry_no"
            ),
            models.CheckConstraint(
                condition=models.Q(debit__gte=0), name="line_debit_non_negative"
            ),
            models.CheckConstraint(
                condition=models.Q(credit__gte=0), name="line_credit_non_negative"
            ),
            # A line is either a debit or a credit, never both.
            models.CheckConstraint(
                condition=models.Q(debit=0) | models.Q(credit=0),
                name="line_single_sided",
            ),
            # ... and never neither.
            models.CheckConstraint(
                condition=models.Q(debit__gt=0) | models.Q(credit__gt=0),
                name="line_not_zero",
            ),
        ]
        indexes = [
            models.Index(
                fields=["organization", "account"], name="line_org_account_idx"
            ),
        ]

    def __str__(self) -> str:  # pragma: no cover - debugging aid
        side = f"Dr {self.debit}" if self.debit else f"Cr {self.credit}"
        return f"{self.entry_id}#{self.line_no} {side}"

    @property
    def signed_amount(self):
        """Positive for a debit, negative for a credit."""
        return self.debit - self.credit


class NumberSeries(TenantScopedModel):
    """A monotonic document counter, allocated under a row lock.

    Keeping the counter in a table (rather than deriving it from ``MAX(...)``)
    makes numbering O(1) and immune to gaps closing after a rollback.
    """

    code = models.CharField(max_length=32)
    name = models.CharField(max_length=64)
    prefix = models.CharField(max_length=16, blank=True, default="")
    next_number = models.PositiveIntegerField(default=1)
    padding = models.PositiveSmallIntegerField(default=4)

    objects = TenantManager()
    all_objects = AllObjectsManager()

    class Meta:
        db_table = "ledger_number_series"
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "code"], name="uniq_series_org_code"
            ),
        ]

    def __str__(self) -> str:  # pragma: no cover - debugging aid
        return f"{self.code} -> {self.format(self.next_number)}"

    def format(self, number: int) -> str:
        body = str(number).zfill(self.padding)
        return f"{self.prefix}-{body}" if self.prefix else body
