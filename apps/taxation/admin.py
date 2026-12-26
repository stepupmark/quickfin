"""Admin for the GST masters."""

from __future__ import annotations

from django.contrib import admin

from apps.core.admin import TenantScopedAdmin
from apps.taxation.models import HSNCode, TaxRate


@admin.register(TaxRate)
class TaxRateAdmin(TenantScopedAdmin):
    list_display = ["name", "organization", "total_rate", "cgst_rate", "sgst_rate", "igst_rate", "is_active"]
    list_filter = ["is_active", "organization"]
    search_fields = ["name"]


@admin.register(HSNCode)
class HSNCodeAdmin(TenantScopedAdmin):
    list_display = ["code", "code_type", "description", "organization", "default_tax_rate", "is_active"]
    list_filter = ["code_type", "is_active", "organization"]
    search_fields = ["code", "description"]
    autocomplete_fields = ["default_tax_rate"]
