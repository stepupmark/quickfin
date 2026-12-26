"""Serializers for receipts, payments and allocations.

Output serialises every money field through DRF's ``DecimalField`` (which coerces to
string by default), so no amount ever round-trips through a JavaScript float. Input
serializers stay thin: all validation lives in :mod:`apps.payments.services`.
"""

from __future__ import annotations

from rest_framework import serializers

from apps.payments.constants import PaymentMode, PaymentType
from apps.payments.models import Payment, PaymentAllocation


class PaymentAllocationSerializer(serializers.ModelSerializer):
    document_kind = serializers.SerializerMethodField()
    document_id = serializers.SerializerMethodField()
    document_number = serializers.SerializerMethodField()
    document_date = serializers.SerializerMethodField()

    class Meta:
        model = PaymentAllocation
        fields = [
            "id",
            "payment",
            "invoice",
            "bill",
            "document_kind",
            "document_id",
            "document_number",
            "document_date",
            "amount",
            "created_at",
        ]
        read_only_fields = fields

    def get_document_kind(self, obj) -> str | None:
        if obj.invoice_id:
            return "SALES_INVOICE"
        if obj.bill_id:
            return "PURCHASE_BILL"
        return None

    def get_document_id(self, obj) -> str | None:
        document = obj.document
        return str(document.pk) if document is not None else None

    def get_document_number(self, obj) -> str | None:
        document = obj.document
        return document.number if document is not None else None

    def get_document_date(self, obj):
        document = obj.document
        return document.document_date if document is not None else None


class PaymentSerializer(serializers.ModelSerializer):
    party_name = serializers.SerializerMethodField()
    bank_account_code = serializers.CharField(
        source="bank_account.code", read_only=True, default=None
    )
    journal_entry_number = serializers.CharField(
        source="journal_entry.entry_number", read_only=True, default=None
    )
    allocations = PaymentAllocationSerializer(many=True, read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id",
            "number",
            "payment_type",
            "customer",
            "supplier",
            "party_name",
            "payment_date",
            "mode",
            "bank_account",
            "bank_account_code",
            "instrument_no",
            "reference",
            "amount",
            "unallocated_amount",
            "narration",
            "status",
            "journal_entry",
            "journal_entry_number",
            "posted_at",
            "posted_by",
            "is_reversed",
            "allocations",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_party_name(self, obj) -> str | None:
        party = obj.party
        return party.name if party is not None else None


# --- Input ----------------------------------------------------------------------


class _PaymentWriteSerializer(serializers.Serializer):
    payment_type = serializers.ChoiceField(choices=PaymentType.choices)
    payment_date = serializers.DateField()
    amount = serializers.DecimalField(max_digits=19, decimal_places=4)
    customer = serializers.UUIDField(required=False, allow_null=True)
    supplier = serializers.UUIDField(required=False, allow_null=True)
    mode = serializers.ChoiceField(
        choices=PaymentMode.choices, required=False, default=PaymentMode.BANK
    )
    bank_account = serializers.UUIDField(required=False, allow_null=True)
    instrument_no = serializers.CharField(
        max_length=64, required=False, allow_blank=True, default=""
    )
    reference = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    narration = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, attrs):
        """A receipt carries a customer; a payment carries a supplier. Never both."""
        payment_type = attrs.get("payment_type")
        if payment_type == PaymentType.RECEIPT:
            if not attrs.get("customer"):
                raise serializers.ValidationError(
                    {"customer": "A receipt requires the customer paying."}
                )
            attrs.pop("supplier", None)
        elif payment_type == PaymentType.PAYMENT:
            if not attrs.get("supplier"):
                raise serializers.ValidationError(
                    {"supplier": "A payment requires the supplier being paid."}
                )
            attrs.pop("customer", None)
        return attrs


class _PaymentUpdateSerializer(serializers.Serializer):
    """Every field optional: an update is a partial by default. Drafts only."""

    payment_date = serializers.DateField(required=False)
    amount = serializers.DecimalField(max_digits=19, decimal_places=4, required=False)
    mode = serializers.ChoiceField(choices=PaymentMode.choices, required=False)
    bank_account = serializers.UUIDField(required=False, allow_null=True)
    instrument_no = serializers.CharField(max_length=64, required=False, allow_blank=True)
    reference = serializers.CharField(max_length=64, required=False, allow_blank=True)
    narration = serializers.CharField(required=False, allow_blank=True)


class PaymentWriteSerializer(_PaymentWriteSerializer):
    pass


class PaymentUpdateSerializer(_PaymentUpdateSerializer):
    pass


class AllocationWriteSerializer(serializers.Serializer):
    """Apply part of a posted payment to one invoice (receipt) or bill (payment)."""

    amount = serializers.DecimalField(max_digits=19, decimal_places=4)
    invoice = serializers.UUIDField(required=False, allow_null=True)
    bill = serializers.UUIDField(required=False, allow_null=True)


class DocumentPostSerializer(serializers.Serializer):
    posting_date = serializers.DateField(required=False, allow_null=True)


class DocumentVoidSerializer(serializers.Serializer):
    reversal_date = serializers.DateField(required=False, allow_null=True)
