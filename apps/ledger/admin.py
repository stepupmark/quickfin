"""Admin for the chart of accounts, journal entries and number series."""

from __future__ import annotations

from django.contrib import admin

from apps.core.admin import TenantScopedAdmin
from apps.ledger.models import Account, JournalEntry, JournalLine, NumberSeries


@admin.register(Account)
class AccountAdmin(TenantScopedAdmin):
    list_display = ["code", "name", "account_type", "organization", "is_group", "is_active"]
    list_filter = ["account_type", "is_group", "is_active", "organization"]
    search_fields = ["code", "name", "system_key"]
    autocomplete_fields = ["parent"]


@admin.register(JournalEntry)
class JournalEntryAdmin(TenantScopedAdmin):
    list_display = [
        "entry_number",
        "entry_date",
        "voucher_type",
        "status",
        "organization",
        "total_debit",
        "total_credit",
    ]
    list_filter = ["status", "voucher_type", "organization"]
    search_fields = ["entry_number", "narration", "reference"]
    date_hierarchy = "entry_date"
    raw_id_fields = ["reversal_of", "posted_by", "created_by"]


@admin.register(JournalLine)
class JournalLineAdmin(TenantScopedAdmin):
    list_display = ["entry", "line_no", "account", "debit", "credit"]
    list_filter = ["organization"]
    search_fields = ["entry__entry_number", "account__code", "account__name"]
    autocomplete_fields = ["entry", "account"]


@admin.register(NumberSeries)
class NumberSeriesAdmin(TenantScopedAdmin):
    list_display = ["code", "name", "organization", "prefix", "next_number", "padding"]
    list_filter = ["organization"]
    search_fields = ["code", "name", "prefix"]
