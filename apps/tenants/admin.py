"""Admin for organizations, financial years and accounting periods."""

from __future__ import annotations

from django.contrib import admin

from apps.core.admin import TenantScopedAdmin
from apps.tenants.models import (
    AccountingPeriod,
    FinancialYear,
    Organization,
    OrganizationSettings,
)


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = [
        "name",
        "slug",
        "organization_type",
        "parent",
        "base_currency",
        "is_active",
    ]
    list_filter = ["organization_type", "is_active", "base_currency"]
    search_fields = ["name", "legal_name", "slug", "gstin", "pan"]
    prepopulated_fields = {"slug": ("name",)}
    autocomplete_fields = ["parent"]


@admin.register(FinancialYear)
class FinancialYearAdmin(TenantScopedAdmin):
    list_display = ["name", "organization", "start_date", "end_date", "is_closed"]
    list_filter = ["is_closed", "organization"]
    search_fields = ["name"]
    date_hierarchy = "start_date"


@admin.register(AccountingPeriod)
class AccountingPeriodAdmin(TenantScopedAdmin):
    list_display = [
        "name",
        "organization",
        "financial_year",
        "period_start",
        "period_end",
        "status",
    ]
    list_filter = ["status", "organization"]
    search_fields = ["name"]


@admin.register(OrganizationSettings)
class OrganizationSettingsAdmin(admin.ModelAdmin):
    list_display = [
        "organization",
        "require_idempotency_key",
        "auto_post_invoices",
        "default_payment_terms_days",
    ]
    search_fields = ["organization__name"]
