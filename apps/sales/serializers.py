"""Serializers for sales invoices and credit notes.

Output serialises every money field as a fixed-scale string (DRF's ``DecimalField``
coerces to string by default), so no amount ever round-trips through a JavaScript float.
Input serializers stay thin: all validation lives in
:mod:`apps.sales.services`.
"""

from __future__ import annotations

from rest_framework import serializers

from apps.sales.models import CreditNote, SalesInvoice, SalesInvoiceLine
from apps.sales.services import allocated_amount, outstanding_amount


class SalesLineSerializer(serializers.ModelSerializer):
    tax_rate_name = serializers.CharField(source="tax_rate.name", read_only=True, default=None)
    revenue_account_code = serializers.CharField(
        source="revenue_account.code", read_only=True, default=None
    )

    class Meta:
        model = SalesInvoiceLine
        fields = [
            "id",
            "line_no",
            "item_name",
            "description",
            "hsn_code",
            "quantity",
            "uom",
            "unit_price",
            "discount",
            "taxable_value",
            "tax_rate",
            "tax_rate_name",
            "cgst",
            "sgst",
            "igst",
            "cess",
            "line_total",
            "revenue_account",
            "revenue_account_code",
        ]
        read_only_fields = fields


class SalesDocumentSerializer(serializers.ModelSerializer):
    """The read shape an invoice and a credit note share."""

    customer_name = serializers.CharField(source="customer.name", read_only=True)
    journal_entry_number = serializers.CharField(
        source="journal_entry.entry_number", read_only=True, default=None
    )
    allocated_amount = serializers.SerializerMethodField()
    outstanding_amount = serializers.SerializerMethodField()
    tax_total = serializers.SerializerMethodField()

    class Meta:
        fields = [
            "id",
            "number",
            "document_date",
            "due_date",
            "customer",
            "customer_name",
            "place_of_supply",
            "supply_type",
            "reference",
            "narration",
            "terms",
            "discount_total",
            "taxable_value",
            "cgst_total",
            "sgst_total",
            "igst_total",
            "cess_total",
            "tax_total",
            "round_off",
            "grand_total",
            "amount_in_words",
            "status",
            "journal_entry",
            "journal_entry_number",
            "posted_at",
            "posted_by",
            "is_reversed",
            "allocated_amount",
            "outstanding_amount",
            "lines",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_allocated_amount(self, obj) -> str:
        return format(allocated_amount(obj), "f")

    def get_outstanding_amount(self, obj) -> str:
        return format(outstanding_amount(obj), "f")

    def get_tax_total(self, obj) -> str:
        return format(obj.tax_total, "f")


class SalesInvoiceSerializer(SalesDocumentSerializer):
    lines = SalesLineSerializer(many=True, read_only=True)

    class Meta(SalesDocumentSerializer.Meta):
        model = SalesInvoice


class CreditNoteSerializer(SalesDocumentSerializer):
    lines = SalesLineSerializer(many=True, read_only=True)
    against_invoice_number = serializers.CharField(
        source="against_invoice.number", read_only=True, default=None
    )

    class Meta(SalesDocumentSerializer.Meta):
        model = CreditNote
        fields = SalesDocumentSerializer.Meta.fields + ["against_invoice", "against_invoice_number"]


# --- Input ----------------------------------------------------------------------


class SalesLineInputSerializer(serializers.Serializer):
    item_name = serializers.CharField(max_length=255)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    hsn_code = serializers.CharField(max_length=8, required=False, allow_blank=True, default="")
    quantity = serializers.DecimalField(
        max_digits=19, decimal_places=4, required=False, default=1
    )
    uom = serializers.CharField(max_length=16, required=False, allow_blank=True, default="NOS")
    unit_price = serializers.DecimalField(max_digits=19, decimal_places=4, default=0)
    discount = serializers.DecimalField(
        max_digits=19, decimal_places=4, required=False, default=0
    )
    tax_rate = serializers.UUIDField(required=False, allow_null=True, default=None)
    revenue_account = serializers.UUIDField(required=False, allow_null=True, default=None)


class _DocumentWriteSerializer(serializers.Serializer):
    document_date = serializers.DateField()
    due_date = serializers.DateField(required=False, allow_null=True)
    customer = serializers.UUIDField()
    place_of_supply = serializers.CharField(max_length=2, required=False, allow_blank=True)
    reference = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    narration = serializers.CharField(required=False, allow_blank=True, default="")
    terms = serializers.CharField(required=False, allow_blank=True, default="")
    lines = SalesLineInputSerializer(many=True, allow_empty=False)


class _DocumentUpdateSerializer(serializers.Serializer):
    """Every field optional: an update is a partial by default. Drafts only."""

    document_date = serializers.DateField(required=False)
    due_date = serializers.DateField(required=False, allow_null=True)
    customer = serializers.UUIDField(required=False)
    place_of_supply = serializers.CharField(max_length=2, required=False, allow_blank=True)
    reference = serializers.CharField(max_length=64, required=False, allow_blank=True)
    narration = serializers.CharField(required=False, allow_blank=True)
    terms = serializers.CharField(required=False, allow_blank=True)
    lines = SalesLineInputSerializer(many=True, required=False, allow_empty=False)


class SalesInvoiceWriteSerializer(_DocumentWriteSerializer):
    pass


class SalesInvoiceUpdateSerializer(_DocumentUpdateSerializer):
    pass


class CreditNoteWriteSerializer(_DocumentWriteSerializer):
    against_invoice = serializers.UUIDField(required=False, allow_null=True, default=None)


class CreditNoteUpdateSerializer(_DocumentUpdateSerializer):
    against_invoice = serializers.UUIDField(required=False, allow_null=True)


class DocumentPostSerializer(serializers.Serializer):
    posting_date = serializers.DateField(required=False, allow_null=True)


class DocumentVoidSerializer(serializers.Serializer):
    reversal_date = serializers.DateField(required=False, allow_null=True)
