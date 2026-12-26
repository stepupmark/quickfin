"""Serializers for the chart of accounts and journal entries.

Output serialises money as fixed-scale strings (``DecimalField`` defaults to string
coercion), so no value ever round-trips through a JavaScript float.
"""

from __future__ import annotations

from decimal import Decimal

from rest_framework import serializers

from apps.ledger.constants import AccountType, VoucherType
from apps.ledger.models import Account, JournalEntry, JournalLine


class AccountSerializer(serializers.ModelSerializer):
    parent_code = serializers.CharField(source="parent.code", read_only=True, default=None)
    normal_balance = serializers.CharField(read_only=True)

    class Meta:
        model = Account
        fields = [
            "id",
            "code",
            "name",
            "account_type",
            "parent",
            "parent_code",
            "is_group",
            "is_active",
            "system_key",
            "description",
            "currency",
            "normal_balance",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "code", "account_type", "created_at", "updated_at"]


class AccountCreateSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=20)
    name = serializers.CharField(max_length=255)
    account_type = serializers.ChoiceField(choices=AccountType.choices)
    parent = serializers.UUIDField(required=False, allow_null=True)
    is_group = serializers.BooleanField(default=False)
    system_key = serializers.CharField(
        max_length=32, required=False, allow_blank=True, default=""
    )
    description = serializers.CharField(required=False, allow_blank=True, default="")
    currency = serializers.CharField(max_length=3, required=False, allow_blank=True, default="")


class AccountUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=255, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    is_active = serializers.BooleanField(required=False)
    is_group = serializers.BooleanField(required=False)
    system_key = serializers.CharField(max_length=32, required=False, allow_blank=True)
    parent = serializers.UUIDField(required=False, allow_null=True)


class JournalLineInputSerializer(serializers.Serializer):
    account = serializers.UUIDField()
    debit = serializers.DecimalField(
        max_digits=19, decimal_places=4, required=False, default=Decimal("0")
    )
    credit = serializers.DecimalField(
        max_digits=19, decimal_places=4, required=False, default=Decimal("0")
    )
    description = serializers.CharField(
        max_length=255, required=False, allow_blank=True, default=""
    )


class JournalLineSerializer(serializers.ModelSerializer):
    account_code = serializers.CharField(source="account.code", read_only=True)
    account_name = serializers.CharField(source="account.name", read_only=True)

    class Meta:
        model = JournalLine
        fields = [
            "id",
            "line_no",
            "account",
            "account_code",
            "account_name",
            "debit",
            "credit",
            "description",
        ]


class JournalEntrySerializer(serializers.ModelSerializer):
    lines = JournalLineSerializer(many=True, read_only=True)
    reversal_of_number = serializers.CharField(
        source="reversal_of.entry_number", read_only=True, default=None
    )
    is_reversed = serializers.BooleanField(read_only=True, default=False)

    class Meta:
        model = JournalEntry
        fields = [
            "id",
            "entry_number",
            "entry_date",
            "posting_date",
            "voucher_type",
            "status",
            "narration",
            "reference",
            "currency",
            "total_debit",
            "total_credit",
            "posted_at",
            "posted_by",
            "created_by",
            "reversal_of",
            "reversal_of_number",
            "is_reversed",
            "lines",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class JournalEntryCreateSerializer(serializers.Serializer):
    entry_date = serializers.DateField()
    voucher_type = serializers.ChoiceField(
        choices=VoucherType.choices, default=VoucherType.JOURNAL
    )
    narration = serializers.CharField(required=False, allow_blank=True, default="")
    reference = serializers.CharField(
        max_length=64, required=False, allow_blank=True, default=""
    )
    post = serializers.BooleanField(default=True)
    posting_date = serializers.DateField(required=False, allow_null=True)
    lines = JournalLineInputSerializer(many=True, allow_empty=False)

    def validate_lines(self, value):
        if len(value) < 2:
            raise serializers.ValidationError(
                "A journal entry needs at least two lines."
            )
        return value


class JournalEntryReverseSerializer(serializers.Serializer):
    reversal_date = serializers.DateField(required=False, allow_null=True)
    narration = serializers.CharField(required=False, allow_blank=True, default="")
