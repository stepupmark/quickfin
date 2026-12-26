"""Admin for purchase bills and debit notes."""

from __future__ import annotations

from django.contrib import admin

from apps.core.admin import TenantScopedAdmin
from apps.purchasing.models import DebitNote, DebitNoteLine, PurchaseBill, PurchaseBillLine


class PurchaseBillLineInline(admin.TabularInline):
    model = PurchaseBillLine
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
        "expense_account",
    ]
    autocomplete_fields = ["tax_rate", "expense_account"]
    show_change_link = True


class DebitNoteLineInline(admin.TabularInline):
    model = DebitNoteLine
    extra = 0
    fields = PurchaseBillLineInline.fields
    autocomplete_fields = ["tax_rate", "expense_account"]
    show_change_link = True


@admin.register(PurchaseBill)
class PurchaseBillAdmin(TenantScopedAdmin):
    list_display = [
        "number",
        "organization",
        "supplier",
        "document_date",
        "grand_total",
        "status",
    ]
    list_filter = ["status", "supply_type", "itc_eligible", "reverse_charge", "organization"]
    search_fields = ["number", "reference", "supplier_bill_no", "supplier__name"]
    date_hierarchy = "document_date"
    autocomplete_fields = ["supplier", "journal_entry"]
    inlines = [PurchaseBillLineInline]


@admin.register(DebitNote)
class DebitNoteAdmin(TenantScopedAdmin):
    list_display = [
        "number",
        "organization",
        "supplier",
        "document_date",
        "grand_total",
        "status",
    ]
    list_filter = ["status", "supply_type", "organization"]
    search_fields = ["number", "reference", "supplier__name"]
    date_hierarchy = "document_date"
    autocomplete_fields = ["supplier", "against_bill", "journal_entry"]
    inlines = [DebitNoteLineInline]


@admin.register(PurchaseBillLine)
class PurchaseBillLineAdmin(TenantScopedAdmin):
    list_display = ["bill", "line_no", "item_name", "quantity", "line_total"]
    search_fields = ["item_name", "bill__number"]
    autocomplete_fields = ["bill", "tax_rate", "expense_account"]


@admin.register(DebitNoteLine)
class DebitNoteLineAdmin(TenantScopedAdmin):
    list_display = ["debit_note", "line_no", "item_name", "quantity", "line_total"]
    search_fields = ["item_name", "debit_note__number"]
    autocomplete_fields = ["debit_note", "tax_rate", "expense_account"]
