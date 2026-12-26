"""Serializers for the GST masters."""

from __future__ import annotations

from rest_framework import serializers

from apps.taxation.constants import CODE_TYPES
from apps.taxation.models import HSNCode, TaxRate


class TaxRateSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaxRate
        fields = [
            "id",
            "name",
            "total_rate",
            "cgst_rate",
            "sgst_rate",
            "igst_rate",
            "cess_rate",
            "effective_from",
            "effective_to",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class TaxRateWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=64)
    total_rate = serializers.DecimalField(max_digits=5, decimal_places=2)
    cgst_rate = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, default=0)
    sgst_rate = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, default=0)
    igst_rate = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, default=0)
    cess_rate = serializers.DecimalField(max_digits=5, decimal_places=2, required=False, default=0)
    effective_from = serializers.DateField(required=False, allow_null=True, default=None)
    effective_to = serializers.DateField(required=False, allow_null=True, default=None)
    is_active = serializers.BooleanField(required=False, default=True)


class TaxRateUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=64, required=False)
    total_rate = serializers.DecimalField(max_digits=5, decimal_places=2, required=False)
    cgst_rate = serializers.DecimalField(max_digits=5, decimal_places=2, required=False)
    sgst_rate = serializers.DecimalField(max_digits=5, decimal_places=2, required=False)
    igst_rate = serializers.DecimalField(max_digits=5, decimal_places=2, required=False)
    cess_rate = serializers.DecimalField(max_digits=5, decimal_places=2, required=False)
    effective_from = serializers.DateField(required=False, allow_null=True)
    effective_to = serializers.DateField(required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False)


class HSNCodeSerializer(serializers.ModelSerializer):
    default_tax_rate_name = serializers.CharField(
        source="default_tax_rate.name", read_only=True, default=None
    )

    class Meta:
        model = HSNCode
        fields = [
            "id",
            "code",
            "code_type",
            "description",
            "default_tax_rate",
            "default_tax_rate_name",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class HSNCodeWriteSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=8)
    code_type = serializers.ChoiceField(choices=CODE_TYPES, default="GOODS")
    description = serializers.CharField(max_length=255, required=False, allow_blank=True)
    default_tax_rate = serializers.UUIDField(required=False, allow_null=True, default=None)
    is_active = serializers.BooleanField(required=False, default=True)


class HSNCodeUpdateSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=8, required=False)
    code_type = serializers.ChoiceField(choices=CODE_TYPES, required=False)
    description = serializers.CharField(max_length=255, required=False, allow_blank=True)
    default_tax_rate = serializers.UUIDField(required=False, allow_null=True)
    is_active = serializers.BooleanField(required=False)
