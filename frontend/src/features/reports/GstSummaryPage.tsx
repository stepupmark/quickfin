import { useQuery } from "@tanstack/react-query";
import { startOfMonth } from "date-fns";
import { useState } from "react";

import { QueryBoundary } from "@/components/common/QueryBoundary";
import { ReportFrame } from "@/components/common/ReportFrame";
import { DateRangeBar, RangeNote } from "@/components/common/ReportFilters";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { Money } from "@/components/ui/MoneyText";
import { reportsApi } from "@/features/reports/api";
import type { GstSideTotals } from "@/lib/api/models";
import { qk } from "@/lib/api/queryKeys";
import { cn } from "@/lib/cn";
import { toISODate, todayISO } from "@/lib/dates";
import { toDecimal } from "@/lib/money";

function SideCard({ title, subtitle, totals }: { title: string; subtitle: string; totals: GstSideTotals }) {
  const rows: { label: string; value: string; strong?: boolean }[] = [
    { label: "Taxable value", value: totals.taxable_value },
    { label: "CGST", value: totals.cgst },
    { label: "SGST", value: totals.sgst },
    { label: "IGST", value: totals.igst },
    { label: "Cess", value: totals.cess },
    { label: "Tax total", value: totals.tax_total, strong: true },
  ];

  return (
    <Card className="overflow-hidden">
      <CardHeader>
        <div>
          <CardTitle>{title}</CardTitle>
          <p className="mt-0.5 text-[12px] text-muted">{subtitle}</p>
        </div>
      </CardHeader>
      <table className="w-full border-collapse text-[13px]">
        <tbody>
          {rows.map((row) => (
            <tr key={row.label} className="border-b border-line last:border-0">
              <td className={cn("px-4 py-2", row.strong ? "font-semibold text-ink" : "text-muted")}>{row.label}</td>
              <td className="px-4 py-2 text-right">
                <Money
                  value={row.value}
                  className={row.strong ? "font-semibold text-ink" : undefined}
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}

export default function GstSummaryPage() {
  const [range, setRange] = useState({
    start: toISODate(startOfMonth(new Date())),
    end: todayISO(),
  });
  const params = { start: range.start || undefined, end: range.end || undefined };

  const query = useQuery({
    queryKey: qk.reports.gstSummary(params),
    queryFn: () => reportsApi.gstSummary(params),
  });

  return (
    <ReportFrame
      eyebrow="Reports"
      title="GST summary"
      description="Output tax on sales against the input tax credit on purchases, and the net that follows."
      toolbar={<DateRangeBar value={range} onChange={setRange} />}
    >
      <QueryBoundary query={query} loadingLabel="Summarising GST…">
        {(data) => {
          const owes = toDecimal(data.net_tax_payable).greaterThan(0);

          return (
            <div className="flex flex-col gap-4">
              <RangeNote start={data.start} end={data.end} />

              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                <SideCard
                  title="Outward supplies (GSTR-1)"
                  subtitle="Sales invoices less credit notes"
                  totals={data.outward}
                />
                <SideCard
                  title="Inward supplies / ITC (GSTR-3B)"
                  subtitle="Purchase bills less debit notes"
                  totals={data.inward_itc}
                />
              </div>

              <Card>
                <CardBody className="flex flex-wrap items-center justify-between gap-4">
                  <div className="min-w-0">
                    <div className="text-[11px] font-semibold uppercase tracking-[0.14em] text-faint">
                      Net tax payable
                    </div>
                    <p className="mt-1 text-[12.5px] text-muted">
                      {owes
                        ? "Output tax less input tax credit — this amount is due for the period."
                        : "No net tax is due; the input credit carries forward to the next period."}
                    </p>
                  </div>
                  <Money
                    value={data.net_tax_payable}
                    tone={owes ? "danger" : "success"}
                    className="text-[28px] font-semibold"
                  />
                </CardBody>
              </Card>
            </div>
          );
        }}
      </QueryBoundary>
    </ReportFrame>
  );
}
