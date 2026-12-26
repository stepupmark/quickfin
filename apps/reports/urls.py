"""Report URL routes."""

from __future__ import annotations

from django.urls import path

from apps.reports.views import (
    BalanceSheetView,
    DayBookView,
    GeneralLedgerView,
    PartyStatementView,
    PayablesAgingView,
    ProfitLossView,
    PurchaseRegisterView,
    ReceivablesAgingView,
    SalesRegisterView,
    TrialBalanceView,
)

urlpatterns = [
    path("trial-balance/", TrialBalanceView.as_view(), name="report-trial-balance"),
    path("general-ledger/", GeneralLedgerView.as_view(), name="report-general-ledger"),
    path("profit-and-loss/", ProfitLossView.as_view(), name="report-profit-and-loss"),
    path("balance-sheet/", BalanceSheetView.as_view(), name="report-balance-sheet"),
    path("day-book/", DayBookView.as_view(), name="report-day-book"),
    path("sales-register/", SalesRegisterView.as_view(), name="report-sales-register"),
    path("purchase-register/", PurchaseRegisterView.as_view(), name="report-purchase-register"),
    path("receivables-aging/", ReceivablesAgingView.as_view(), name="report-receivables-aging"),
    path("payables-aging/", PayablesAgingView.as_view(), name="report-payables-aging"),
    path("party-statement/", PartyStatementView.as_view(), name="report-party-statement"),
]
