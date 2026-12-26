import type { ReactNode } from "react";
import {
  BookOpenCheck,
  Boxes,
  CalendarRange,
  FileSpreadsheet,
  Gauge,
  LayoutDashboard,
  Percent,
  Receipt,
  ScrollText,
  Settings2,
  Users,
  Wallet,
} from "lucide-react";

export interface NavItem {
  label: string;
  to: string;
  /** Rendered in the sidebar. */
  icon: ReactNode;
  /** Exact match only (used for the index routes). */
  end?: boolean;
  /** Only shown to these roles; omitted means every role. */
  needs?: "write" | "admin";
}

export interface NavSection {
  id: string;
  label: string;
  items: NavItem[];
}

/**
 * The sidebar map. Sections follow the order a set of books is actually
 * assembled: set up the company, define the masters, keep the journal, raise
 * documents, take money, then read the reports.
 */
export const NAV_SECTIONS: NavSection[] = [
  {
    id: "overview",
    label: "Overview",
    items: [
      { label: "Dashboard", to: "/", icon: <LayoutDashboard />, end: true },
    ],
  },
  {
    id: "setup",
    label: "Setup",
    items: [
      { label: "Organisations", to: "/setup/organisations", icon: <Boxes /> },
      { label: "Members", to: "/setup/members", icon: <Users /> },
      { label: "Financial Years", to: "/setup/financial-years", icon: <CalendarRange />, needs: "admin" },
      { label: "Accounting Periods", to: "/setup/periods", icon: <Settings2 /> },
    ],
  },
  {
    id: "masters",
    label: "Masters",
    items: [
      { label: "Chart of Accounts", to: "/masters/accounts", icon: <ScrollText /> },
      { label: "Customers", to: "/masters/customers", icon: <Users /> },
      { label: "Suppliers", to: "/masters/suppliers", icon: <Users /> },
      { label: "Tax Rates", to: "/masters/tax-rates", icon: <Percent />, needs: "admin" },
      { label: "HSN / SAC Codes", to: "/masters/hsn-codes", icon: <Boxes />, needs: "admin" },
    ],
  },
  {
    id: "ledger",
    label: "Ledger",
    items: [
      { label: "Journal Entries", to: "/journal", icon: <BookOpenCheck /> },
    ],
  },
  {
    id: "documents",
    label: "Documents",
    items: [
      { label: "Sales Invoices", to: "/sales/invoices", icon: <Receipt /> },
      { label: "Credit Notes", to: "/sales/credit-notes", icon: <Receipt /> },
      { label: "Purchase Bills", to: "/purchases/bills", icon: <FileSpreadsheet /> },
      { label: "Debit Notes", to: "/purchases/debit-notes", icon: <FileSpreadsheet /> },
    ],
  },
  {
    id: "money",
    label: "Money",
    items: [
      { label: "Payments & Receipts", to: "/payments", icon: <Wallet /> },
    ],
  },
  {
    id: "reports",
    label: "Reports",
    items: [
      { label: "Day Book", to: "/reports/day-book", icon: <Gauge /> },
      { label: "Trial Balance", to: "/reports/trial-balance", icon: <Gauge /> },
      { label: "General Ledger", to: "/reports/general-ledger", icon: <Gauge /> },
      { label: "Profit & Loss", to: "/reports/profit-and-loss", icon: <Gauge /> },
      { label: "Balance Sheet", to: "/reports/balance-sheet", icon: <Gauge /> },
      { label: "Sales Register", to: "/reports/sales-register", icon: <Gauge /> },
      { label: "Purchase Register", to: "/reports/purchase-register", icon: <Gauge /> },
      { label: "Receivables Aging", to: "/reports/receivables-aging", icon: <Gauge /> },
      { label: "Payables Aging", to: "/reports/payables-aging", icon: <Gauge /> },
      { label: "Party Statement", to: "/reports/party-statement", icon: <Gauge /> },
      { label: "GST Summary", to: "/reports/gst-summary", icon: <Gauge /> },
      { label: "GSTR-1", to: "/reports/gstr-1", icon: <Gauge /> },
      { label: "GSTR-3B", to: "/reports/gstr-3b", icon: <Gauge /> },
    ],
  },
];
