"""Serializers for organizations, financial years and accounting periods."""

from __future__ import annotations

from rest_framework import serializers

from apps.tenants.models import (
    AccountingPeriod,
    FinancialYear,
    Organization,
    OrganizationSettings,
    PeriodStatus,
)


class OrganizationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = [
            "id",
            "name",
            "legal_name",
            "slug",
            "organization_type",
            "parent",
            "base_currency",
            "country_code",
            "state_code",
            "gstin",
            "pan",
            "timezone",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "slug", "created_at", "updated_at"]


class OrganizationSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrganizationSettings
        fields = [
            "require_idempotency_key",
            "auto_post_invoices",
            "default_payment_terms_days",
            "invoice_title",
            "invoice_terms",
            "invoice_footer",
            "bank_details",
            "logo_url",
            "allow_credit_note_exceeding_invoice",
        ]


class OrganizationCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=255)
    legal_name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    organization_type = serializers.ChoiceField(
        choices=Organization._meta.get_field("organization_type").choices,
        default="STANDALONE",
    )
    parent = serializers.UUIDField(required=False, allow_null=True)
    base_currency = serializers.CharField(max_length=3, default="INR")
    country_code = serializers.CharField(max_length=2, default="IN")
    state_code = serializers.CharField(max_length=2, required=False, allow_blank=True)
    gstin = serializers.CharField(max_length=15, required=False, allow_blank=True)
    pan = serializers.CharField(max_length=10, required=False, allow_blank=True)
    timezone = serializers.CharField(max_length=64, required=False, default="Asia/Kolkata")


class FinancialYearSerializer(serializers.ModelSerializer):
    class Meta:
        model = FinancialYear
        fields = [
            "id",
            "name",
            "start_date",
            "end_date",
            "is_closed",
            "closed_at",
            "created_at",
        ]
        read_only_fields = ["id", "is_closed", "closed_at", "created_at"]


class FinancialYearCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=32)
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    generate_periods = serializers.BooleanField(default=True)

    def validate(self, attrs):
        if attrs["start_date"] >= attrs["end_date"]:
            raise serializers.ValidationError(
                {"end_date": "End date must be after the start date."}
            )
        return attrs


class AccountingPeriodSerializer(serializers.ModelSerializer):
    financial_year_name = serializers.CharField(source="financial_year.name", read_only=True)
    is_open_for_posting = serializers.BooleanField(read_only=True)

    class Meta:
        model = AccountingPeriod
        fields = [
            "id",
            "financial_year",
            "financial_year_name",
            "name",
            "period_start",
            "period_end",
            "status",
            "is_open_for_posting",
            "locked_at",
            "locked_by",
        ]
        read_only_fields = ["id", "locked_at", "locked_by"]


class PeriodStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=PeriodStatus.choices)
