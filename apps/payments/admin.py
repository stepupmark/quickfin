"""Admin for payments and their allocations."""

from __future__ import annotations

from django.contrib import admin

from apps.core.admin import TenantScopedAdmin
from apps.payments.models import Payment, PaymentAllocation


class PaymentAllocationInline(admin.TabularInline):
    model = PaymentAllocation
    extra = 0
    fields = ["invoice", "bill", "amount"]
    autocomplete_fields = ["invoice", "bill"]
    show_change_link = True


@admin.register(Payment)
class PaymentAdmin(TenantScopedAdmin):
    list_display = [
        "number",
        "organization",
        "payment_type",
        "party_display",
        "payment_date",
        "amount",
        "unallocated_amount",
        "status",
    ]
    list_filter = ["payment_type", "mode", "status", "organization"]
    search_fields = ["number", "reference", "instrument_no", "customer__name", "supplier__name"]
    date_hierarchy = "payment_date"
    autocomplete_fields = ["customer", "supplier", "bank_account", "journal_entry"]
    inlines = [PaymentAllocationInline]

    @admin.display(description="Party")
    def party_display(self, obj) -> str:
        party = obj.party
        return party.name if party is not None else "-"


@admin.register(PaymentAllocation)
class PaymentAllocationAdmin(TenantScopedAdmin):
    list_display = ["payment", "document_display", "amount", "created_at"]
    search_fields = ["payment__number", "invoice__number", "bill__number"]
    autocomplete_fields = ["payment", "invoice", "bill"]

    @admin.display(description="Document")
    def document_display(self, obj) -> str:
        document = obj.document
        return document.number if document is not None else "-"
