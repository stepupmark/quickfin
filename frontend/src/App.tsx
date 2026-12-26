import { lazy, Suspense, type ReactNode } from "react";
import { Navigate, Route, Routes } from "react-router-dom";

import { RequireAuth, RequirePermission } from "@/app/guards";
import { AppProviders } from "@/app/providers";
import { AppShell } from "@/components/layout/AppShell";
import { LoadingState } from "@/components/ui/Feedback";
import { useAuth } from "@/features/auth/AuthProvider";

/* --- Route-level code splitting: each screen ships in its own chunk --------- */

const LoginPage = lazy(() => import("@/features/auth/LoginPage"));
const RegisterPage = lazy(() => import("@/features/auth/RegisterPage"));
const ChangePasswordPage = lazy(() => import("@/features/auth/ChangePasswordPage"));
const NotFoundPage = lazy(() => import("@/features/misc/NotFoundPage"));

const DashboardPage = lazy(() => import("@/features/dashboard/DashboardPage"));

const OrganisationsPage = lazy(() => import("@/features/organisations/OrganisationsPage"));
const MembersPage = lazy(() => import("@/features/members/MembersPage"));
const FinancialYearsPage = lazy(() => import("@/features/periods/FinancialYearsPage"));
const AccountingPeriodsPage = lazy(() => import("@/features/periods/AccountingPeriodsPage"));

const ChartOfAccountsPage = lazy(() => import("@/features/accounts/ChartOfAccountsPage"));
const CustomersPage = lazy(() => import("@/features/parties/CustomersPage"));
const SuppliersPage = lazy(() => import("@/features/parties/SuppliersPage"));
const TaxRatesPage = lazy(() => import("@/features/gst/TaxRatesPage"));
const HsnCodesPage = lazy(() => import("@/features/gst/HsnCodesPage"));

const JournalEntriesPage = lazy(() => import("@/features/journal/JournalEntriesPage"));
const JournalEntryFormPage = lazy(() => import("@/features/journal/JournalEntryFormPage"));
const JournalEntryDetailPage = lazy(() => import("@/features/journal/JournalEntryDetailPage"));

const SalesInvoicesPage = lazy(() => import("@/features/sales/SalesInvoicesPage"));
const SalesInvoiceFormPage = lazy(() => import("@/features/sales/SalesInvoiceFormPage"));
const SalesInvoiceDetailPage = lazy(() => import("@/features/sales/SalesInvoiceDetailPage"));
const CreditNotesPage = lazy(() => import("@/features/sales/CreditNotesPage"));
const CreditNoteFormPage = lazy(() => import("@/features/sales/CreditNoteFormPage"));
const CreditNoteDetailPage = lazy(() => import("@/features/sales/CreditNoteDetailPage"));

const PurchaseBillsPage = lazy(() => import("@/features/purchases/PurchaseBillsPage"));
const PurchaseBillFormPage = lazy(() => import("@/features/purchases/PurchaseBillFormPage"));
const PurchaseBillDetailPage = lazy(() => import("@/features/purchases/PurchaseBillDetailPage"));
const DebitNotesPage = lazy(() => import("@/features/purchases/DebitNotesPage"));
const DebitNoteFormPage = lazy(() => import("@/features/purchases/DebitNoteFormPage"));
const DebitNoteDetailPage = lazy(() => import("@/features/purchases/DebitNoteDetailPage"));

const PaymentsPage = lazy(() => import("@/features/payments/PaymentsPage"));
const PaymentFormPage = lazy(() => import("@/features/payments/PaymentFormPage"));
const PaymentDetailPage = lazy(() => import("@/features/payments/PaymentDetailPage"));

const DayBookPage = lazy(() => import("@/features/reports/DayBookPage"));
const TrialBalancePage = lazy(() => import("@/features/reports/TrialBalancePage"));
const GeneralLedgerPage = lazy(() => import("@/features/reports/GeneralLedgerPage"));
const ProfitAndLossPage = lazy(() => import("@/features/reports/ProfitAndLossPage"));
const BalanceSheetPage = lazy(() => import("@/features/reports/BalanceSheetPage"));
const SalesRegisterPage = lazy(() => import("@/features/reports/SalesRegisterPage"));
const PurchaseRegisterPage = lazy(() => import("@/features/reports/PurchaseRegisterPage"));
const ReceivablesAgingPage = lazy(() => import("@/features/reports/ReceivablesAgingPage"));
const PayablesAgingPage = lazy(() => import("@/features/reports/PayablesAgingPage"));
const PartyStatementPage = lazy(() => import("@/features/reports/PartyStatementPage"));
const GstSummaryPage = lazy(() => import("@/features/reports/GstSummaryPage"));
const Gstr1Page = lazy(() => import("@/features/reports/Gstr1Page"));
const Gstr3bPage = lazy(() => import("@/features/reports/Gstr3bPage"));

/** Suspense boundary with an in-page loader (keeps the shell mounted). */
function Page({ children }: { children: ReactNode }) {
  return <Suspense fallback={<LoadingState label="Opening…" />}>{children}</Suspense>;
}

/** A signed-in user should never see the login or signup forms. */
function RedirectIfAuthenticated({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  if (status === "authenticated") return <Navigate to="/" replace />;
  return <>{children}</>;
}

function AppRoutes() {
  return (
    <Routes>
      {/* Public */}
      <Route
        path="/login"
        element={
          <RedirectIfAuthenticated>
            <Page>
              <LoginPage />
            </Page>
          </RedirectIfAuthenticated>
        }
      />
      <Route
        path="/register"
        element={
          <RedirectIfAuthenticated>
            <Page>
              <RegisterPage />
            </Page>
          </RedirectIfAuthenticated>
        }
      />

      {/* Authenticated application */}
      <Route element={<RequireAuth />}>
        <Route element={<AppShell />}>
          <Route path="/" element={<Page><DashboardPage /></Page>} />

          {/* Setup */}
          <Route path="/setup/organisations" element={<Page><OrganisationsPage /></Page>} />
          <Route path="/setup/members" element={<Page><MembersPage /></Page>} />
          <Route
            path="/setup/financial-years"
            element={<RequirePermission needs="admin"><Page><FinancialYearsPage /></Page></RequirePermission>}
          />
          <Route path="/setup/periods" element={<Page><AccountingPeriodsPage /></Page>} />

          {/* Account */}
          <Route path="/account/change-password" element={<Page><ChangePasswordPage /></Page>} />

          {/* Masters */}
          <Route path="/masters/accounts" element={<Page><ChartOfAccountsPage /></Page>} />
          <Route path="/masters/customers" element={<Page><CustomersPage /></Page>} />
          <Route path="/masters/suppliers" element={<Page><SuppliersPage /></Page>} />
          <Route
            path="/masters/tax-rates"
            element={<RequirePermission needs="admin"><Page><TaxRatesPage /></Page></RequirePermission>}
          />
          <Route
            path="/masters/hsn-codes"
            element={<RequirePermission needs="admin"><Page><HsnCodesPage /></Page></RequirePermission>}
          />

          {/* Ledger */}
          <Route path="/journal" element={<Page><JournalEntriesPage /></Page>} />
          <Route
            path="/journal/new"
            element={<RequirePermission needs="write"><Page><JournalEntryFormPage /></Page></RequirePermission>}
          />
          <Route path="/journal/:id" element={<Page><JournalEntryDetailPage /></Page>} />

          {/* Sales documents */}
          <Route path="/sales/invoices" element={<Page><SalesInvoicesPage /></Page>} />
          <Route
            path="/sales/invoices/new"
            element={<RequirePermission needs="write"><Page><SalesInvoiceFormPage /></Page></RequirePermission>}
          />
          <Route path="/sales/invoices/:id" element={<Page><SalesInvoiceDetailPage /></Page>} />
          <Route
            path="/sales/invoices/:id/edit"
            element={<RequirePermission needs="write"><Page><SalesInvoiceFormPage /></Page></RequirePermission>}
          />

          <Route path="/sales/credit-notes" element={<Page><CreditNotesPage /></Page>} />
          <Route
            path="/sales/credit-notes/new"
            element={<RequirePermission needs="write"><Page><CreditNoteFormPage /></Page></RequirePermission>}
          />
          <Route path="/sales/credit-notes/:id" element={<Page><CreditNoteDetailPage /></Page>} />
          <Route
            path="/sales/credit-notes/:id/edit"
            element={<RequirePermission needs="write"><Page><CreditNoteFormPage /></Page></RequirePermission>}
          />

          {/* Purchase documents */}
          <Route path="/purchases/bills" element={<Page><PurchaseBillsPage /></Page>} />
          <Route
            path="/purchases/bills/new"
            element={<RequirePermission needs="write"><Page><PurchaseBillFormPage /></Page></RequirePermission>}
          />
          <Route path="/purchases/bills/:id" element={<Page><PurchaseBillDetailPage /></Page>} />
          <Route
            path="/purchases/bills/:id/edit"
            element={<RequirePermission needs="write"><Page><PurchaseBillFormPage /></Page></RequirePermission>}
          />

          <Route path="/purchases/debit-notes" element={<Page><DebitNotesPage /></Page>} />
          <Route
            path="/purchases/debit-notes/new"
            element={<RequirePermission needs="write"><Page><DebitNoteFormPage /></Page></RequirePermission>}
          />
          <Route path="/purchases/debit-notes/:id" element={<Page><DebitNoteDetailPage /></Page>} />
          <Route
            path="/purchases/debit-notes/:id/edit"
            element={<RequirePermission needs="write"><Page><DebitNoteFormPage /></Page></RequirePermission>}
          />

          {/* Money */}
          <Route path="/payments" element={<Page><PaymentsPage /></Page>} />
          <Route
            path="/payments/new"
            element={<RequirePermission needs="write"><Page><PaymentFormPage /></Page></RequirePermission>}
          />
          <Route path="/payments/:id" element={<Page><PaymentDetailPage /></Page>} />
          <Route
            path="/payments/:id/edit"
            element={<RequirePermission needs="write"><Page><PaymentFormPage /></Page></RequirePermission>}
          />

          {/* Reports */}
          <Route path="/reports/day-book" element={<Page><DayBookPage /></Page>} />
          <Route path="/reports/trial-balance" element={<Page><TrialBalancePage /></Page>} />
          <Route path="/reports/general-ledger" element={<Page><GeneralLedgerPage /></Page>} />
          <Route path="/reports/profit-and-loss" element={<Page><ProfitAndLossPage /></Page>} />
          <Route path="/reports/balance-sheet" element={<Page><BalanceSheetPage /></Page>} />
          <Route path="/reports/sales-register" element={<Page><SalesRegisterPage /></Page>} />
          <Route path="/reports/purchase-register" element={<Page><PurchaseRegisterPage /></Page>} />
          <Route path="/reports/receivables-aging" element={<Page><ReceivablesAgingPage /></Page>} />
          <Route path="/reports/payables-aging" element={<Page><PayablesAgingPage /></Page>} />
          <Route path="/reports/party-statement" element={<Page><PartyStatementPage /></Page>} />
          <Route path="/reports/gst-summary" element={<Page><GstSummaryPage /></Page>} />
          <Route path="/reports/gstr-1" element={<Page><Gstr1Page /></Page>} />
          <Route path="/reports/gstr-3b" element={<Page><Gstr3bPage /></Page>} />
        </Route>
      </Route>

      <Route path="*" element={<Page><NotFoundPage /></Page>} />
    </Routes>
  );
}

export function App() {
  return (
    <AppProviders>
      <AppRoutes />
    </AppProviders>
  );
}
