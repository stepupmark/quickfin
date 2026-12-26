"""Serializers that shape the report payloads and document them for OpenAPI.

Money is a ``DecimalField`` with ``coerce_to_string`` left on, so the wire format is
``"1234.5678"`` rather than a float.
"""

from __future__ import annotations

from rest_framework import serializers


class _MoneyField(serializers.DecimalField):
    def __init__(self, **kwargs):
        kwargs.setdefault("max_digits", 19)
        kwargs.setdefault("decimal_places", 4)
        kwargs.setdefault("coerce_to_string", True)
        super().__init__(**kwargs)


class AccountRefSerializer(serializers.Serializer):
    account_id = serializers.UUIDField()
    code = serializers.CharField()
    name = serializers.CharField()


class TrialBalanceLineSerializer(AccountRefSerializer):
    account_type = serializers.CharField()
    debit_total = _MoneyField()
    credit_total = _MoneyField()
    net_debit = _MoneyField()
    net_credit = _MoneyField()
    balance = _MoneyField()


class TrialBalanceSerializer(serializers.Serializer):
    start = serializers.DateField(allow_null=True)
    as_of = serializers.DateField(allow_null=True)
    lines = TrialBalanceLineSerializer(many=True)
    total_debit = _MoneyField()
    total_credit = _MoneyField()
    is_balanced = serializers.BooleanField()


class GeneralLedgerRowSerializer(serializers.Serializer):
    entry_id = serializers.UUIDField()
    entry_number = serializers.CharField()
    entry_date = serializers.DateField()
    narration = serializers.CharField()
    description = serializers.CharField()
    debit = _MoneyField()
    credit = _MoneyField()
    balance = _MoneyField()


class GeneralLedgerSerializer(serializers.Serializer):
    account = AccountRefSerializer()
    date_from = serializers.DateField(allow_null=True)
    date_to = serializers.DateField(allow_null=True)
    opening_balance = _MoneyField()
    rows = GeneralLedgerRowSerializer(many=True)
    total_debit = _MoneyField()
    total_credit = _MoneyField()
    closing_balance = _MoneyField()


class AmountLineSerializer(AccountRefSerializer):
    amount = _MoneyField()


class ProfitLossSerializer(serializers.Serializer):
    start = serializers.DateField(allow_null=True)
    end = serializers.DateField(allow_null=True)
    income_lines = AmountLineSerializer(many=True)
    expense_lines = AmountLineSerializer(many=True)
    total_income = _MoneyField()
    total_expense = _MoneyField()
    net_profit = _MoneyField()


class BalanceSheetSerializer(serializers.Serializer):
    as_of = serializers.DateField(allow_null=True)
    assets = AmountLineSerializer(many=True)
    liabilities = AmountLineSerializer(many=True)
    equity = AmountLineSerializer(many=True)
    total_assets = _MoneyField()
    total_liabilities = _MoneyField()
    total_equity = _MoneyField()
    current_earnings = _MoneyField()
    total_liabilities_and_equity = _MoneyField()
    difference = _MoneyField()
    is_balanced = serializers.BooleanField()


# --- Day book -------------------------------------------------------------------


class DayBookLineSerializer(serializers.Serializer):
    account_code = serializers.CharField()
    account_name = serializers.CharField()
    description = serializers.CharField()
    debit = _MoneyField()
    credit = _MoneyField()


class DayBookEntrySerializer(serializers.Serializer):
    entry_id = serializers.UUIDField()
    entry_number = serializers.CharField()
    entry_date = serializers.DateField()
    voucher_type = serializers.CharField()
    narration = serializers.CharField()
    reference = serializers.CharField()
    total_debit = _MoneyField()
    total_credit = _MoneyField()
    lines = DayBookLineSerializer(many=True)


class DayBookSerializer(serializers.Serializer):
    start = serializers.DateField(allow_null=True)
    end = serializers.DateField(allow_null=True)
    rows = DayBookEntrySerializer(many=True)
    total_debit = _MoneyField()
    total_credit = _MoneyField()


# --- Registers ------------------------------------------------------------------


class RegisterRowSerializer(serializers.Serializer):
    kind = serializers.CharField()
    document_id = serializers.UUIDField()
    number = serializers.CharField()
    document_date = serializers.DateField()
    due_date = serializers.DateField(allow_null=True)
    party_id = serializers.UUIDField()
    party_name = serializers.CharField()
    party_gstin = serializers.CharField()
    place_of_supply = serializers.CharField()
    supply_type = serializers.CharField()
    taxable_value = _MoneyField()
    cgst = _MoneyField()
    sgst = _MoneyField()
    igst = _MoneyField()
    cess = _MoneyField()
    grand_total = _MoneyField()
    status = serializers.CharField()


class RegisterTotalsSerializer(serializers.Serializer):
    taxable_value = _MoneyField()
    cgst = _MoneyField()
    sgst = _MoneyField()
    igst = _MoneyField()
    cess = _MoneyField()
    grand_total = _MoneyField()


class RegisterSerializer(serializers.Serializer):
    start = serializers.DateField(allow_null=True)
    end = serializers.DateField(allow_null=True)
    count = serializers.IntegerField()
    totals = RegisterTotalsSerializer()
    rows = RegisterRowSerializer(many=True)


class SalesRegisterSerializer(RegisterSerializer):
    pass


class PurchaseRegisterSerializer(RegisterSerializer):
    pass


# --- Aging ----------------------------------------------------------------------


class AgingPartySerializer(serializers.Serializer):
    party_id = serializers.UUIDField()
    party_name = serializers.CharField()
    days_0_30 = _MoneyField(source="0-30")
    days_31_60 = _MoneyField(source="31-60")
    days_61_90 = _MoneyField(source="61-90")
    days_over_90 = _MoneyField(source="90+")
    total = _MoneyField()


class AgingBucketTotalsSerializer(serializers.Serializer):
    days_0_30 = _MoneyField(source="0-30")
    days_31_60 = _MoneyField(source="31-60")
    days_61_90 = _MoneyField(source="61-90")
    days_over_90 = _MoneyField(source="90+")


class AgingSerializer(serializers.Serializer):
    as_of = serializers.DateField(allow_null=True)
    parties = AgingPartySerializer(many=True)
    bucket_totals = AgingBucketTotalsSerializer()
    total = _MoneyField()


class ReceivablesAgingSerializer(AgingSerializer):
    pass


class PayablesAgingSerializer(AgingSerializer):
    pass


# --- Party statement ------------------------------------------------------------


class PartyStatementRowSerializer(serializers.Serializer):
    date = serializers.DateField()
    kind = serializers.CharField()
    document_id = serializers.UUIDField()
    number = serializers.CharField()
    due_date = serializers.DateField(allow_null=True)
    debit = _MoneyField()
    credit = _MoneyField()
    balance = _MoneyField()


class PartyStatementSerializer(serializers.Serializer):
    party_type = serializers.CharField()
    party_id = serializers.UUIDField()
    party_name = serializers.CharField()
    date_from = serializers.DateField(allow_null=True)
    date_to = serializers.DateField(allow_null=True)
    opening_balance = _MoneyField()
    rows = PartyStatementRowSerializer(many=True)
    total_debit = _MoneyField()
    total_credit = _MoneyField()
    closing_balance = _MoneyField()


# --- GST returns ----------------------------------------------------------------


class GstBreakupSerializer(serializers.Serializer):
    taxable_value = _MoneyField()
    cgst = _MoneyField()
    sgst = _MoneyField()
    igst = _MoneyField()
    cess = _MoneyField()
    tax_total = _MoneyField()


class GstSummarySerializer(serializers.Serializer):
    start = serializers.DateField(allow_null=True)
    end = serializers.DateField(allow_null=True)
    outward = GstBreakupSerializer()
    inward_itc = GstBreakupSerializer()
    net_tax_payable = _MoneyField()


class Gstr1InvoiceSerializer(serializers.Serializer):
    invoice_number = serializers.CharField()
    invoice_date = serializers.DateField()
    party_gstin = serializers.CharField()
    party_name = serializers.CharField()
    place_of_supply = serializers.CharField()
    supply_type = serializers.CharField()
    invoice_value = _MoneyField()
    taxable_value = _MoneyField()
    cgst = _MoneyField()
    sgst = _MoneyField()
    igst = _MoneyField()
    cess = _MoneyField()


class Gstr1TotalsSerializer(serializers.Serializer):
    invoice_value = _MoneyField()
    taxable_value = _MoneyField()
    cgst = _MoneyField()
    sgst = _MoneyField()
    igst = _MoneyField()
    cess = _MoneyField()


class Gstr1GroupingSerializer(serializers.Serializer):
    key = serializers.CharField(allow_null=True)
    taxable_value = _MoneyField()
    cgst = _MoneyField()
    sgst = _MoneyField()
    igst = _MoneyField()
    cess = _MoneyField()
    quantity = _MoneyField(required=False)


class Gstr1Serializer(serializers.Serializer):
    start = serializers.DateField(allow_null=True)
    end = serializers.DateField(allow_null=True)
    b2b = Gstr1InvoiceSerializer(many=True)
    b2b_totals = Gstr1TotalsSerializer()
    b2b_credit_notes = Gstr1InvoiceSerializer(many=True)
    b2b_credit_note_totals = Gstr1TotalsSerializer()
    rate_wise = Gstr1GroupingSerializer(many=True)
    hsn_summary = Gstr1GroupingSerializer(many=True)


class Gstr3bOutwardSerializer(serializers.Serializer):
    taxable_value = _MoneyField()
    igst = _MoneyField()
    cgst = _MoneyField()
    sgst = _MoneyField()
    cess = _MoneyField()


class Gstr3bItcSerializer(serializers.Serializer):
    igst = _MoneyField()
    cgst = _MoneyField()
    sgst = _MoneyField()
    cess = _MoneyField()


class Gstr3bPayableSerializer(Gstr3bItcSerializer):
    total = _MoneyField()


class Gstr3bSerializer(serializers.Serializer):
    start = serializers.DateField(allow_null=True)
    end = serializers.DateField(allow_null=True)
    outward_taxable_supplies = Gstr3bOutwardSerializer()
    itc_available = Gstr3bItcSerializer()
    tax_payable = Gstr3bPayableSerializer()
