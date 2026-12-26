import { useQuery, type UseQueryResult } from "@tanstack/react-query";
import { startOfMonth, startOfYear } from "date-fns";
import { AlertCircle, ArrowDownLeft, ArrowUpRight, BookOpenCheck, Receipt, TrendingUp } from "lucide-react";
import type { ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";

import { NAV_SECTIONS } from "@/app/nav";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader, CardTitle, StatTile, type StatTileProps } from "@/components/ui/Card";
import { EmptyState, Skeleton } from "@/components/ui/Feedback";
import { Money } from "@/components/ui/MoneyText";
import { PageHeader } from "@/components/ui/PageHeader";
import { Tooltip } from "@/components/ui/Tooltip";
import { useAuth } from "@/features/auth/AuthProvider";
import { journalApi } from "@/features/journal/api";
import { reportsApi } from "@/features/reports/api";
import { qk } from "@/lib/api/queryKeys";
import { cn } from "@/lib/cn";
import { formatDate, todayISO, toISODate } from "@/lib/dates";
import { errorMessage } from "@/lib/errors";
import { toDecimal } from "@/lib/money";
import { VOUCHER_TYPE_LABELS } from "@/lib/options";
import { roleLabel } from "@/lib/permissions";

/**
 * The control room: a greeting, the day's headline figures, the tax position,
 * recent postings and a quick-links map of the books. Every figure is fetched
 * in its own query and rendered behind its own tiny boundary, so a single
 * failing or slow endpoint never blanks the whole screen.
 */
export default function DashboardPage() {
  const { user, activeMembership, role, canWrite, isAdmin } = useAuth();
  const navigate = useNavigate();

  const today = todayISO();
  const monthStart = toISODate(startOfMonth(new Date()));
  const yearStart = toISODate(startOfYear(new Date()));

  const hour = new Date().getHours();
  const partOfDay = hour < 12 ? "morning" : hour < 17 ? "afternoon" : "evening";
  const firstName = user?.full_name?.trim().split(/\s+/)[0] || "there";
  const orgName = activeMembership?.organization_name ?? "this company";

  const netProfit = useQuery({
    queryKey: qk.reports.profitAndLoss({ start: yearStart, end: today }),
    queryFn: () => reportsApi.profitAndLoss({ start: yearStart, end: today }),
  });

  const receivables = useQuery({
    queryKey: qk.reports.receivablesAging({ as_of: today }),
    queryFn: () => reportsApi.receivablesAging({ as_of: today }),
  });

  const payables = useQuery({
    queryKey: qk.reports.payablesAging({ as_of: today }),
    queryFn: () => reportsApi.payablesAging({ as_of: today }),
  });

  const sales = useQuery({
    queryKey: qk.reports.salesRegister({ start: monthStart, end: today }),
    queryFn: () => reportsApi.salesRegister({ start: monthStart, end: today }),
  });

  const gst = useQuery({
    queryKey: qk.reports.gstSummary({ start: monthStart, end: today }),
    queryFn: () => reportsApi.gstSummary({ start: monthStart, end: today }),
  });

  const recent = useQuery({
    queryKey: qk.journalEntries.list({ page: 1, page_size: 6, ordering: "-entry_date" }),
    queryFn: () => journalApi.list({ page: 1, page_size: 6, ordering: "-entry_date" }),
  });

  return (
    <div className="flex flex-col gap-6 animate-fade-up">
      <PageHeader
        eyebrow="Overview"
        title={`Good ${partOfDay}, ${firstName}`}
        description={`A live snapshot of ${orgName}, viewed as ${roleLabel(role)}.`}
        actions={
          canWrite && (
            <>
              <Button variant="outline" leftIcon={<BookOpenCheck />} onClick={() => navigate("/journal/new")}>
                New journal entry
              </Button>
              <Button variant="primary" leftIcon={<Receipt />} onClick={() => navigate("/sales/invoices/new")}>
                New sales invoice
              </Button>
            </>
          )
        }
      />

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatQuery
          query={netProfit}
          label="Net profit"
          sub="FY to date"
          icon={<TrendingUp />}
          valueOf={(data) => ({
            value: <Money value={data.net_profit} />,
            tone: toDecimal(data.net_profit).isNegative() ? "danger" : "success",
          })}
        />
        <StatQuery
          query={receivables}
          label="Receivables"
          sub="As on today"
          icon={<ArrowDownLeft />}
          valueOf={(data) => ({ value: <Money value={data.total} /> })}
        />
        <StatQuery
          query={payables}
          label="Payables"
          sub="As on today"
          icon={<ArrowUpRight />}
          valueOf={(data) => ({ value: <Money value={data.total} /> })}
        />
        <StatQuery
          query={sales}
          label="Sales"
          sub="This month"
          icon={<Receipt />}
          valueOf={(data) => ({ value: <Money value={data.totals.grand_total} /> })}
        />
      </section>

      <Card>
        <CardHeader>
          <CardTitle>GST position this month</CardTitle>
          <Link to="/reports/gst-summary" className="text-[13px] font-medium text-primary hover:underline">
            View GST summary
          </Link>
        </CardHeader>
        <CardBody>
          <Async
            query={gst}
            loading={
              <div className="grid grid-cols-3 gap-6">
                {Array.from({ length: 3 }).map((_, index) => (
                  <div key={index}>
                    <Skeleton className="h-3 w-20" />
                    <Skeleton className="mt-3 h-5 w-28" />
                  </div>
                ))}
              </div>
            }
            error={<QuietError>Couldn't load the GST position.</QuietError>}
          >
            {(data) => (
              <div className="grid grid-cols-3 divide-x divide-line">
                <GstCell label="Outward tax" value={data.outward.tax_total} />
                <GstCell label="Input tax credit" value={data.inward_itc.tax_total} />
                <GstCell label="Net tax payable" value={data.net_tax_payable} emphasis />
              </div>
            )}
          </Async>
        </CardBody>
      </Card>

      <Card className="overflow-hidden">
        <CardHeader>
          <CardTitle>Recent journal entries</CardTitle>
          <Link to="/journal" className="text-[13px] font-medium text-primary hover:underline">
            All entries
          </Link>
        </CardHeader>
        <Async
          query={recent}
          loading={<RecentSkeleton />}
          error={
            <div className="p-4">
              <QuietError>Couldn't load recent entries.</QuietError>
            </div>
          }
        >
          {(data) =>
            data.results.length === 0 ? (
              <EmptyState
                icon={<BookOpenCheck />}
                title="No journal entries yet"
                description="Entries you post will show up here."
              />
            ) : (
              <ul className="divide-y divide-line">
                {data.results.map((entry) => (
                  <li key={entry.id}>
                    <Link
                      to={`/journal/${entry.id}`}
                      className="flex items-center gap-3 px-4 py-2.5 transition-colors hover:bg-surface-muted"
                    >
                      <span className="figure w-28 shrink-0 truncate text-[12.5px] text-ink-soft">
                        {entry.entry_number}
                      </span>
                      <span className="w-24 shrink-0 text-[12.5px] text-muted">{formatDate(entry.entry_date)}</span>
                      <Badge className="shrink-0">{VOUCHER_TYPE_LABELS[entry.voucher_type]}</Badge>
                      <span className="min-w-0 flex-1 truncate text-[13px] text-ink-soft">
                        {entry.narration || "—"}
                      </span>
                      <Money value={entry.total_debit} className="shrink-0 text-[13px]" />
                    </Link>
                  </li>
                ))}
              </ul>
            )
          }
        </Async>
      </Card>

      <section className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
        {NAV_SECTIONS.filter((section) => section.id !== "overview").map((section) => {
          const items = section.items.filter(
            (item) => !item.needs || (item.needs === "write" ? canWrite : isAdmin),
          );
          if (items.length === 0) return null;
          return (
            <Card key={section.id}>
              <CardHeader>
                <CardTitle>{section.label}</CardTitle>
              </CardHeader>
              <CardBody className="grid grid-cols-1 gap-1 sm:grid-cols-2">
                {items.map((item) => (
                  <Link
                    key={item.to}
                    to={item.to}
                    className="group flex items-center gap-2.5 rounded-md px-2.5 py-2 text-[13px] text-ink-soft transition-colors hover:bg-surface-muted hover:text-ink"
                  >
                    <span className="text-faint transition-colors group-hover:text-primary [&>svg]:h-4 [&>svg]:w-4">
                      {item.icon}
                    </span>
                    <span className="truncate">{item.label}</span>
                  </Link>
                ))}
              </CardBody>
            </Card>
          );
        })}
      </section>
    </div>
  );
}

/* --- Local boundaries: one per widget so a single failure stays contained --- */

/** Renders a query's loading / error / data states inline, without unmounting siblings. */
function Async<T>({
  query,
  loading,
  error,
  children,
}: {
  query: UseQueryResult<T, unknown>;
  loading: ReactNode;
  error: ReactNode;
  children: (data: T) => ReactNode;
}) {
  if (query.isLoading) return <>{loading}</>;
  if (query.isError || !query.data) return <>{error}</>;
  return <>{children(query.data)}</>;
}

/** A headline figure that owns its own query, skeleton and quiet failure state. */
function StatQuery<T>({
  query,
  label,
  sub,
  icon,
  valueOf,
}: {
  query: UseQueryResult<T, unknown>;
  label: string;
  sub: string;
  icon: ReactNode;
  valueOf: (data: T) => { value: ReactNode; tone?: StatTileProps["tone"] };
}) {
  if (query.isLoading) {
    return (
      <div className="rounded-lg border border-line bg-surface p-4 shadow-card">
        <Skeleton className="h-3 w-20" />
        <Skeleton className="mt-3 h-6 w-32" />
        <Skeleton className="mt-2.5 h-3 w-14" />
      </div>
    );
  }

  if (query.isError || !query.data) {
    return (
      <Tooltip content={query.error ? errorMessage(query.error) : "This figure is unavailable right now."}>
        <div className="cursor-default">
          <StatTile
            label={label}
            value={<span className="text-faint">—</span>}
            sub={`${sub} — unavailable`}
            icon={icon}
          />
        </div>
      </Tooltip>
    );
  }

  const { value, tone } = valueOf(query.data);
  return <StatTile label={label} value={value} sub={sub} tone={tone} icon={icon} />;
}

/** One column of the GST strip. */
function GstCell({ label, value, emphasis }: { label: string; value: string; emphasis?: boolean }) {
  return (
    <div className="px-5 first:pl-0 last:pr-0">
      <div className="text-[11px] font-semibold uppercase tracking-[0.12em] text-faint">{label}</div>
      <Money value={value} className={cn("mt-1.5 block", emphasis && "text-[15px] font-semibold text-ink")} />
    </div>
  );
}

/** A muted, non-alarming failure note for an inline card region. */
function QuietError({ children }: { children: ReactNode }) {
  return (
    <div className="flex items-center gap-2 text-[13px] text-faint">
      <AlertCircle className="h-3.5 w-3.5 shrink-0" />
      <span>{children}</span>
    </div>
  );
}

function RecentSkeleton() {
  return (
    <ul className="divide-y divide-line">
      {Array.from({ length: 6 }).map((_, index) => (
        <li key={index} className="flex items-center gap-3 px-4 py-3">
          <Skeleton className="h-3.5 w-24" />
          <Skeleton className="h-3.5 w-20" />
          <Skeleton className="h-3.5 flex-1" />
          <Skeleton className="h-3.5 w-20" />
        </li>
      ))}
    </ul>
  );
}
