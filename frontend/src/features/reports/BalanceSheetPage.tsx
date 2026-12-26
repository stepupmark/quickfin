import { useQuery } from "@tanstack/react-query";
import { Scale } from "lucide-react";
import { useState, type ReactNode } from "react";

import { QueryBoundary } from "@/components/common/QueryBoundary";
import { ReportFrame } from "@/components/common/ReportFrame";
import { DateRangeBar, RangeNote } from "@/components/common/ReportFilters";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { Alert } from "@/components/ui/Feedback";
import { Money } from "@/components/ui/MoneyText";
import { reportsApi } from "@/features/reports/api";
import type { BalanceSheetLine } from "@/lib/api/models";
import { qk } from "@/lib/api/queryKeys";
import { todayISO } from "@/lib/dates";

function SheetSection({
  title,
  lines,
  total,
  totalLabel,
  extraRow,
}: {
  title: string;
  lines: BalanceSheetLine[];
  total: string;
  totalLabel: string;
  extraRow?: ReactNode;
}) {
  return (
    <Card className="overflow-hidden">
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <table className="w-full border-collapse text-[13px]">
        <tbody>
          {lines.length === 0 && !extraRow && (
            <tr>
              <td className="px-4 py-3 text-faint" colSpan={2}>
                Nothing recorded.
              </td>
            </tr>
          )}
          {lines.map((line) => (
            <tr key={line.code} className="border-b border-line last:border-0">
              <td className="px-4 py-1.5 text-ink-soft">
                <span className="figure mr-1.5 text-[12px] text-faint">{line.code}</span>
                {line.name}
              </td>
              <td className="px-4 py-1.5 text-right">
                <Money value={line.amount} symbol={false} />
              </td>
            </tr>
          ))}
          {extraRow}
        </tbody>
        <tfoot>
          <tr className="border-t-2 border-line-strong bg-surface-muted">
            <td className="px-4 py-2 font-semibold text-ink">{totalLabel}</td>
            <td className="px-4 py-2 text-right font-semibold text-ink">
              <Money value={total} symbol={false} />
            </td>
          </tr>
        </tfoot>
      </table>
    </Card>
  );
}

export default function BalanceSheetPage() {
  const [range, setRange] = useState({ start: "", end: todayISO() });
  const params = { as_of: range.end || undefined };

  const query = useQuery({
    queryKey: qk.reports.balanceSheet(params),
    queryFn: () => reportsApi.balanceSheet(params),
  });

  return (
    <ReportFrame
      eyebrow="Reports"
      title="Balance sheet"
      description="What the business owns and owes on a single date, and the equity that bridges the two."
      toolbar={<DateRangeBar value={range} onChange={setRange} asOfOnly endLabel="As on" />}
    >
      <QueryBoundary query={query} loadingLabel="Assembling the balance sheet…">
        {(data) => (
          <div className="flex flex-col gap-4">
            <RangeNote asOf={data.as_of} />

            <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
              <SheetSection title="Assets" lines={data.assets} total={data.total_assets} totalLabel="Total assets" />

              <div className="flex flex-col gap-4">
                <SheetSection
                  title="Liabilities"
                  lines={data.liabilities}
                  total={data.total_liabilities}
                  totalLabel="Total liabilities"
                />
                <SheetSection
                  title="Equity"
                  lines={data.equity}
                  total={data.total_equity}
                  totalLabel="Total equity"
                  extraRow={
                    <tr className="border-b border-line last:border-0">
                      <td className="px-4 py-1.5 text-ink-soft">Current earnings</td>
                      <td className="px-4 py-1.5 text-right">
                        <Money value={data.current_earnings} symbol={false} />
                      </td>
                    </tr>
                  }
                />
              </div>
            </div>

            <Card>
              <CardBody className="flex flex-col gap-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <span className="text-[13px] text-muted">Total assets</span>
                  <Money value={data.total_assets} className="text-[15px] font-semibold" />
                </div>
                <div className="border-t border-line" />
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <span className="text-[13px] text-muted">Total liabilities and equity</span>
                  <Money value={data.total_liabilities_and_equity} className="text-[15px] font-semibold" />
                </div>

                <Alert
                  tone={data.is_balanced ? "success" : "danger"}
                  icon={data.is_balanced ? undefined : <Scale />}
                  title={data.is_balanced ? "Balanced" : "Out of balance"}
                >
                  {data.is_balanced ? (
                    "Assets equal the sum of liabilities and equity."
                  ) : (
                    <>
                      The books are out by{" "}
                      <Money value={data.difference} tone="danger" className="font-semibold" />. Review the ledger
                      before publishing.
                    </>
                  )}
                </Alert>
              </CardBody>
            </Card>
          </div>
        )}
      </QueryBoundary>
    </ReportFrame>
  );
}
