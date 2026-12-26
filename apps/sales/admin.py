"""Admin for sales invoices and credit notes."""

from __future__ import annotations

from django.contrib import admin

from apps.core.admin import TenantScopedAdmin
from apps.sales.models import CreditNote, CreditNoteLine, SalesInvoice, SalesInvoiceLine


class SalesInvoiceLineInline(admin.TabularInline):
    model = SalesInvoiceLine
    extra = 0
    fields = [
        "line_no",
        "item_name",
        "hsn_code",
        "quantity",
        "uom",
        "unit_price",
        "discount",
        "taxable_value",
        "tax_rate",
        "cgst",
        "sgst",
        "igst",
        "cess",
        "line_total",
        "revenue_account",
    ]
    autocomplete_fields = ["tax_rate", "revenue_account"]
    show_change_link = True


class CreditNoteLineInline(admin.TabularInline):
    model = CreditNoteLine
    extra = 0
    fields = SalesInvoiceLineInline.fields
    autocomplete_fields = ["tax_rate", "revenue_account"]
    show_change_link = True


@admin.register(SalesInvoice)
class SalesInvoiceAdmin(TenantScopedAdmin):
    list_display = [
        "number",
        "organization",
        "customer",
        "document_date",
        "grand_total",
        "status",
    ]
    list_filter = ["status", "supply_type", "organization"]
    search_fields = ["number", "reference", "customer__name"]
    date_hierarchy = "document_date"
    autocomplete_fields = ["customer", "journal_entry"]
    inlines = [SalesInvoiceLineInline]


@admin.register(CreditNote)
class CreditNoteAdmin(TenantScopedAdmin):
    list_display = [
        "number",
        "organization",
        "customer",
        "document_date",
        "grand_total",
        "status",
    ]
    list_filter = ["status", "supply_type", "organization"]
    search_fields = ["number", "reference", "customer__name"]
    date_hierarchy = "document_date"
    autocomplete_fields = ["customer", "against_invoice", "journal_entry"]
    inlines = [CreditNoteLineInline]


@admin.register(SalesInvoiceLine)
class SalesInvoiceLineAdmin(TenantScopedAdmin):
    list_display = ["invoice", "line_no", "item_name", "quantity", "line_total"]
    search_fields = ["item_name", "invoice__number"]
    autocomplete_fields = ["invoice", "tax_rate", "revenue_account"]


@admin.register(CreditNoteLine)
class CreditNoteLineAdmin(TenantScopedAdmin):
    list_display = ["credit_note", "line_no", "item_name", "quantity", "line_total"]
    search_fields = ["item_name", "credit_note__number"]
    autocomplete_fields = ["credit_note", "tax_rate", "revenue_account"]
