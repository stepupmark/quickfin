"""Admin for customers and suppliers."""

from __future__ import annotations

from django.contrib import admin

from apps.core.admin import TenantScopedAdmin
from apps.parties.models import Customer, Supplier


class _PartyAdmin(TenantScopedAdmin):
    list_display = ["name", "organization", "gstin", "state_code", "credit_days", "is_active"]
    list_filter = ["is_active", "state_code", "organization"]
    search_fields = ["name", "legal_name", "gstin", "pan", "phone", "email"]


@admin.register(Customer)
class CustomerAdmin(_PartyAdmin):
    autocomplete_fields = ["receivable_account"]


@admin.register(Supplier)
class SupplierAdmin(_PartyAdmin):
    autocomplete_fields = ["payable_account"]
