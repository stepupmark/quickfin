"""Serializers for purchase bills and debit notes.

Output serialises every money field as a fixed-scale string (DRF's ``DecimalField``
coerces to string by default), so no amount ever round-trips through a JavaScript float.
Input serializers stay thin: all validation lives in
:mod:`apps.purchasing.services`.
"""

from __future__ import annotations

from rest_framework import serializers

from apps.purchasing.models import DebitNote, PurchaseBill, PurchaseBillLine
from apps.purchasing.services import allocated_amount, outstanding_amount


class PurchaseLineSerializer(serializers.ModelSerializer):
    tax_rate_name = serializers.CharField(source="tax_rate.name", read_only=True, default=None)
    expense_account_code = serializers.CharField(
        source="expense_account.code", read_only=True, default=None
    )

    class Meta:
        model = PurchaseBillLine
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
            "expense_account",
            "expense_account_code",
        ]
        read_only_fields = fields


class PurchaseDocumentSerializer(serializers.ModelSerializer):
    """The read shape a bill and a debit note share."""

    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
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
            "supplier",
            "supplier_name",
            "supplier_bill_no",
            "supplier_bill_date",
            "place_of_supply",
            "supply_type",
            "reference",
            "narration",
            "terms",
            "itc_eligible",
            "reverse_charge",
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


class PurchaseBillSerializer(PurchaseDocumentSerializer):
    lines = PurchaseLineSerializer(many=True, read_only=True)

    class Meta(PurchaseDocumentSerializer.Meta):
        model = PurchaseBill


class DebitNoteSerializer(PurchaseDocumentSerializer):
    lines = PurchaseLineSerializer(many=True, read_only=True)
    against_bill_number = serializers.CharField(
        source="against_bill.number", read_only=True, default=None
    )

    class Meta(PurchaseDocumentSerializer.Meta):
        model = DebitNote
        fields = PurchaseDocumentSerializer.Meta.fields + ["against_bill", "against_bill_number"]


# --- Input ----------------------------------------------------------------------


class PurchaseLineInputSerializer(serializers.Serializer):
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
    expense_account = serializers.UUIDField(required=False, allow_null=True, default=None)


class _DocumentWriteSerializer(serializers.Serializer):
    document_date = serializers.DateField()
    due_date = serializers.DateField(required=False, allow_null=True)
    supplier = serializers.UUIDField()
    supplier_bill_no = serializers.CharField(
        max_length=64, required=False, allow_blank=True, default=""
    )
    supplier_bill_date = serializers.DateField(required=False, allow_null=True)
    place_of_supply = serializers.CharField(max_length=2, required=False, allow_blank=True)
    reference = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    narration = serializers.CharField(required=False, allow_blank=True, default="")
    terms = serializers.CharField(required=False, allow_blank=True, default="")
    itc_eligible = serializers.BooleanField(required=False, default=True)
    reverse_charge = serializers.BooleanField(required=False, default=False)
    lines = PurchaseLineInputSerializer(many=True, allow_empty=False)


class _DocumentUpdateSerializer(serializers.Serializer):
    """Every field optional: an update is a partial by default. Drafts only."""

    document_date = serializers.DateField(required=False)
    due_date = serializers.DateField(required=False, allow_null=True)
    supplier = serializers.UUIDField(required=False)
    supplier_bill_no = serializers.CharField(max_length=64, required=False, allow_blank=True)
    supplier_bill_date = serializers.DateField(required=False, allow_null=True)
    place_of_supply = serializers.CharField(max_length=2, required=False, allow_blank=True)
    reference = serializers.CharField(max_length=64, required=False, allow_blank=True)
    narration = serializers.CharField(required=False, allow_blank=True)
    terms = serializers.CharField(required=False, allow_blank=True)
    itc_eligible = serializers.BooleanField(required=False)
    reverse_charge = serializers.BooleanField(required=False)
    lines = PurchaseLineInputSerializer(many=True, required=False, allow_empty=False)


class PurchaseBillWriteSerializer(_DocumentWriteSerializer):
    pass


class PurchaseBillUpdateSerializer(_DocumentUpdateSerializer):
    pass


class DebitNoteWriteSerializer(_DocumentWriteSerializer):
    against_bill = serializers.UUIDField(required=False, allow_null=True, default=None)


class DebitNoteUpdateSerializer(_DocumentUpdateSerializer):
    against_bill = serializers.UUIDField(required=False, allow_null=True)


class DocumentPostSerializer(serializers.Serializer):
    posting_date = serializers.DateField(required=False, allow_null=True)


class DocumentVoidSerializer(serializers.Serializer):
    reversal_date = serializers.DateField(required=False, allow_null=True)
