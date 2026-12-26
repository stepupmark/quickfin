"""Serializers for customers and suppliers.

Input serializers are deliberately thin: all validation lives in ``services.py`` so the
admin, the API and any import tool enforce the same rules. Output serialisers use
``DecimalField`` string coercion, so money never round-trips through a float.
"""

from __future__ import annotations

from rest_framework import serializers

from apps.parties.constants import DEFAULT_CREDIT_DAYS
from apps.parties.models import Customer, Supplier


class ControlAccountSerializer(serializers.Serializer):
    """The receivable/payable control account a party posts against."""

    id = serializers.UUIDField()
    code = serializers.CharField()
    name = serializers.CharField()


class _PartySerializer(serializers.ModelSerializer):
    is_gst_registered = serializers.BooleanField(read_only=True)
    display_state_code = serializers.CharField(read_only=True)

    class Meta:
        fields = [
            "id",
            "name",
            "legal_name",
            "gstin",
            "pan",
            "state_code",
            "display_state_code",
            "is_gst_registered",
            "billing_address",
            "shipping_address",
            "email",
            "phone",
            "credit_days",
            "opening_balance",
            "notes",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class CustomerSerializer(_PartySerializer):
    receivable_account = ControlAccountSerializer(read_only=True)

    class Meta(_PartySerializer.Meta):
        model = Customer
        fields = _PartySerializer.Meta.fields + ["receivable_account"]


class SupplierSerializer(_PartySerializer):
    payable_account = ControlAccountSerializer(read_only=True)

    class Meta(_PartySerializer.Meta):
        model = Supplier
        fields = _PartySerializer.Meta.fields + ["payable_account"]


class _PartyWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=255)
    legal_name = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    gstin = serializers.CharField(max_length=15, required=False, allow_blank=True, allow_null=True, default=None)
    pan = serializers.CharField(max_length=10, required=False, allow_blank=True, default="")
    state_code = serializers.CharField(max_length=2, required=False, allow_blank=True, default="")
    billing_address = serializers.CharField(required=False, allow_blank=True, default="")
    shipping_address = serializers.CharField(required=False, allow_blank=True, default="")
    email = serializers.EmailField(required=False, allow_blank=True, default="")
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")
    credit_days = serializers.IntegerField(required=False, min_value=0, default=DEFAULT_CREDIT_DAYS)
    opening_balance = serializers.DecimalField(
        max_digits=19, decimal_places=4, required=False, default=0
    )
    notes = serializers.CharField(required=False, allow_blank=True, default="")
    is_active = serializers.BooleanField(required=False, default=True)


class CustomerWriteSerializer(_PartyWriteSerializer):
    receivable_account = serializers.UUIDField(required=False, allow_null=True, default=None)


class SupplierWriteSerializer(_PartyWriteSerializer):
    payable_account = serializers.UUIDField(required=False, allow_null=True, default=None)


class _PartyUpdateSerializer(serializers.Serializer):
    """Every field optional: an update is a partial by default."""

    name = serializers.CharField(max_length=255, required=False)
    legal_name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    gstin = serializers.CharField(max_length=15, required=False, allow_blank=True, allow_null=True)
    pan = serializers.CharField(max_length=10, required=False, allow_blank=True)
    state_code = serializers.CharField(max_length=2, required=False, allow_blank=True)
    billing_address = serializers.CharField(required=False, allow_blank=True)
    shipping_address = serializers.CharField(required=False, allow_blank=True)
    email = serializers.EmailField(required=False, allow_blank=True)
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True)
    credit_days = serializers.IntegerField(required=False, min_value=0)
    opening_balance = serializers.DecimalField(max_digits=19, decimal_places=4, required=False)
    notes = serializers.CharField(required=False, allow_blank=True)
    is_active = serializers.BooleanField(required=False)


class CustomerUpdateSerializer(_PartyUpdateSerializer):
    receivable_account = serializers.UUIDField(required=False, allow_null=True)


class SupplierUpdateSerializer(_PartyUpdateSerializer):
    payable_account = serializers.UUIDField(required=False, allow_null=True)
