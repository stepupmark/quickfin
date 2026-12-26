"""Read-only report endpoints.

All four are JSON only - the export formats (PDF, Excel) were explicitly out of
scope for this build.
"""

from __future__ import annotations

from django.utils.dateparse import parse_date
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.constants import ORGANIZATION_HEADER
from apps.core.context import get_current_organization
from apps.core.exceptions import DomainError
from apps.core.permissions import HasAccountingAccess
from apps.ledger.selectors import get_account
from apps.parties.selectors import get_customer, get_supplier
from apps.reports import selectors
from apps.reports.serializers import (
    BalanceSheetSerializer,
    DayBookSerializer,
    GeneralLedgerSerializer,
    GstSummarySerializer,
    Gstr1Serializer,
    Gstr3bSerializer,
    PartyStatementSerializer,
    PayablesAgingSerializer,
    ProfitLossSerializer,
    PurchaseRegisterSerializer,
    ReceivablesAgingSerializer,
    SalesRegisterSerializer,
    TrialBalanceSerializer,
)

TENANT_HEADER_PARAM = OpenApiParameter(
    name=ORGANIZATION_HEADER,
    location=OpenApiParameter.HEADER,
    required=False,
    description="Active organization id. Required for tenant-scoped endpoints.",
)

DATE_PARAMS = [
    TENANT_HEADER_PARAM,
    OpenApiParameter(
        name="start", type=str, location=OpenApiParameter.QUERY, required=False
    ),
    OpenApiParameter(
        name="as_of", type=str, location=OpenApiParameter.QUERY, required=False
    ),
]


class ReportParameterError(DomainError):
    status_code = 400
    code = "invalid_report_parameter"
    default_message = "A required report parameter is missing or invalid."


def _query_date(request, name: str):
    return parse_date(request.query_params.get(name) or "")


class TrialBalanceView(APIView):
    permission_classes = [HasAccountingAccess]

    @extend_schema(
        parameters=DATE_PARAMS,
        responses=TrialBalanceSerializer,
        description="Debit and credit totals per account. Totals must net to zero.",
    )
    def get(self, request):
        payload = selectors.trial_balance(
            get_current_organization().pk,
            start=_query_date(request, "start"),
            as_of=_query_date(request, "as_of"),
        )
        return Response(TrialBalanceSerializer(payload).data)


class GeneralLedgerView(APIView):
    permission_classes = [HasAccountingAccess]

    @extend_schema(
        parameters=[
            TENANT_HEADER_PARAM,
            OpenApiParameter(
                name="account_id",
                type=str,
                location=OpenApiParameter.QUERY,
                required=True,
            ),
            OpenApiParameter(
                name="date_from", type=str, location=OpenApiParameter.QUERY, required=False
            ),
            OpenApiParameter(
                name="date_to", type=str, location=OpenApiParameter.QUERY, required=False
            ),
        ],
        responses=GeneralLedgerSerializer,
        description="Movements on a single account between two dates, with a running balance.",
    )
    def get(self, request):
        organization = get_current_organization()
        account_id = request.query_params.get("account_id")
        if not account_id:
            raise ReportParameterError("Query parameter 'account_id' is required.")
        account = get_account(organization.pk, account_id)
        if account is None:
            raise ReportParameterError(
                "The requested account does not exist.",
                details={"account_id": str(account_id)},
            )

        payload = selectors.general_ledger(
            organization.pk,
            account_id=account.pk,
            date_from=_query_date(request, "date_from"),
            date_to=_query_date(request, "date_to"),
        )
        payload["account"] = {
            "account_id": str(account.pk),
            "code": account.code,
            "name": account.name,
        }
        return Response(GeneralLedgerSerializer(payload).data)


class ProfitLossView(APIView):
    permission_classes = [HasAccountingAccess]

    @extend_schema(
        parameters=DATE_PARAMS,
        responses=ProfitLossSerializer,
        description="Income less expenses over the requested period.",
    )
    def get(self, request):
        payload = selectors.profit_and_loss(
            get_current_organization().pk,
            start=_query_date(request, "start"),
            end=_query_date(request, "end") or _query_date(request, "as_of"),
        )
        return Response(ProfitLossSerializer(payload).data)


class BalanceSheetView(APIView):
    permission_classes = [HasAccountingAccess]

    @extend_schema(
        parameters=DATE_PARAMS,
        responses=BalanceSheetSerializer,
        description="Assets, liabilities and equity as at a date, including current earnings.",
    )
    def get(self, request):
        payload = selectors.balance_sheet(
            get_current_organization().pk, as_of=_query_date(request, "as_of")
        )
        return Response(BalanceSheetSerializer(payload).data)


# --- Book-keeping reports --------------------------------------------------------

PERIOD_PARAMS = [
    TENANT_HEADER_PARAM,
    OpenApiParameter(name="start", type=str, location=OpenApiParameter.QUERY, required=False),
    OpenApiParameter(name="end", type=str, location=OpenApiParameter.QUERY, required=False),
]

AS_OF_PARAMS = [
    TENANT_HEADER_PARAM,
    OpenApiParameter(name="as_of", type=str, location=OpenApiParameter.QUERY, required=False),
]


class DayBookView(APIView):
    permission_classes = [HasAccountingAccess]

    @extend_schema(
        parameters=PERIOD_PARAMS,
        responses=DayBookSerializer,
        description="Every posted voucher in a period, with its lines - the journal in date order.",
    )
    def get(self, request):
        payload = selectors.day_book(
            get_current_organization().pk,
            start=_query_date(request, "start"),
            end=_query_date(request, "end"),
        )
        return Response(DayBookSerializer(payload).data)


class SalesRegisterView(APIView):
    permission_classes = [HasAccountingAccess]

    @extend_schema(
        parameters=PERIOD_PARAMS,
        responses=SalesRegisterSerializer,
        description="Posted sales invoices and credit notes with period totals.",
    )
    def get(self, request):
        payload = selectors.sales_register(
            get_current_organization().pk,
            start=_query_date(request, "start"),
            end=_query_date(request, "end"),
        )
        return Response(SalesRegisterSerializer(payload).data)


class PurchaseRegisterView(APIView):
    permission_classes = [HasAccountingAccess]

    @extend_schema(
        parameters=PERIOD_PARAMS,
        responses=PurchaseRegisterSerializer,
        description="Posted purchase bills and debit notes with period totals.",
    )
    def get(self, request):
        payload = selectors.purchase_register(
            get_current_organization().pk,
            start=_query_date(request, "start"),
            end=_query_date(request, "end"),
        )
        return Response(PurchaseRegisterSerializer(payload).data)


class ReceivablesAgingView(APIView):
    permission_classes = [HasAccountingAccess]

    @extend_schema(
        parameters=AS_OF_PARAMS,
        responses=ReceivablesAgingSerializer,
        description="What customers owe, bucketed by how long it has been outstanding.",
    )
    def get(self, request):
        payload = selectors.receivables_aging(
            get_current_organization().pk, as_of=_query_date(request, "as_of")
        )
        return Response(ReceivablesAgingSerializer(payload).data)


class PayablesAgingView(APIView):
    permission_classes = [HasAccountingAccess]

    @extend_schema(
        parameters=AS_OF_PARAMS,
        responses=PayablesAgingSerializer,
        description="What the organization owes suppliers, bucketed the same way.",
    )
    def get(self, request):
        payload = selectors.payables_aging(
            get_current_organization().pk, as_of=_query_date(request, "as_of")
        )
        return Response(PayablesAgingSerializer(payload).data)


class PartyStatementView(APIView):
    permission_classes = [HasAccountingAccess]

    @extend_schema(
        parameters=[
            TENANT_HEADER_PARAM,
            OpenApiParameter(name="party_type", type=str, location=OpenApiParameter.QUERY, required=True),
            OpenApiParameter(name="party_id", type=str, location=OpenApiParameter.QUERY, required=True),
            OpenApiParameter(name="date_from", type=str, location=OpenApiParameter.QUERY, required=False),
            OpenApiParameter(name="date_to", type=str, location=OpenApiParameter.QUERY, required=False),
        ],
        responses=PartyStatementSerializer,
        description="A running account for one customer or supplier, with an opening balance.",
    )
    def get(self, request):
        organization = get_current_organization()
        party_type = (request.query_params.get("party_type") or "").upper()
        party_id = request.query_params.get("party_id")
        if party_type not in {"CUSTOMER", "SUPPLIER"}:
            raise ReportParameterError(
                "Query parameter 'party_type' must be CUSTOMER or SUPPLIER."
            )
        if not party_id:
            raise ReportParameterError("Query parameter 'party_id' is required.")

        getter = get_customer if party_type == "CUSTOMER" else get_supplier
        party = getter(organization.pk, party_id)
        if party is None:
            raise ReportParameterError(
                "The requested party does not exist.", details={"party_id": str(party_id)}
            )

        payload = selectors.party_statement(
            organization.pk,
            party=party,
            date_from=_query_date(request, "date_from"),
            date_to=_query_date(request, "date_to"),
        )
        return Response(PartyStatementSerializer(payload).data)


# --- GST returns -----------------------------------------------------------------


class GstSummaryView(APIView):
    permission_classes = [HasAccountingAccess]

    @extend_schema(
        parameters=PERIOD_PARAMS,
        responses=GstSummarySerializer,
        description="Output tax less input tax credit for a period: the GSTR-3B headline.",
    )
    def get(self, request):
        payload = selectors.gst_summary(
            get_current_organization().pk,
            start=_query_date(request, "start"),
            end=_query_date(request, "end"),
        )
        return Response(GstSummarySerializer(payload).data)


class Gstr1View(APIView):
    permission_classes = [HasAccountingAccess]

    @extend_schema(
        parameters=PERIOD_PARAMS,
        responses=Gstr1Serializer,
        description="GSTR-1 projections: B2B invoices, credit notes, rate-wise and HSN summaries.",
    )
    def get(self, request):
        payload = selectors.gstr1(
            get_current_organization().pk,
            start=_query_date(request, "start"),
            end=_query_date(request, "end"),
        )
        return Response(Gstr1Serializer(payload).data)


class Gstr3bView(APIView):
    permission_classes = [HasAccountingAccess]

    @extend_schema(
        parameters=PERIOD_PARAMS,
        responses=Gstr3bSerializer,
        description="The GSTR-3B shape: outward supplies, ITC available and the net payable.",
    )
    def get(self, request):
        payload = selectors.gstr3b(
            get_current_organization().pk,
            start=_query_date(request, "start"),
            end=_query_date(request, "end"),
        )
        return Response(Gstr3bSerializer(payload).data)
