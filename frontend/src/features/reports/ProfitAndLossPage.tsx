import { useQuery } from "@tanstack/react-query";
import { startOfMonth } from "date-fns";
import { TrendingUp } from "lucide-react";
import { useState } from "react";

import { QueryBoundary } from "@/components/common/QueryBoundary";
import { ReportFrame } from "@/components/common/ReportFrame";
import { DateRangeBar, RangeNote } from "@/components/common/ReportFilters";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/Feedback";
import { Money } from "@/components/ui/MoneyText";
import { reportsApi } from "@/features/reports/api";
import { qk } from "@/lib/api/queryKeys";
import { toISODate, todayISO } from "@/lib/dates";
import { toDecimal } from "@/lib/money";

const TH = "px-4 py-2 text-[11px] font-semibold uppercase tracking-[0.1em] text-muted";

function SectionRow({ label }: { label: string }) {
  return (
    <tr className="border-b border-line bg-surface-muted/40">
      <td className="px-4 py-2 font-semibold text-ink">{label}</td>
      <td className="px-4 py-2" />
    </tr>
  );
}

function SubtotalRow({ label, value }: { label: string; value: string }) {
  return (
    <tr className="border-b border-line-strong">
      <td className="px-4 py-2 pl-8 font-medium text-ink-soft">{label}</td>
      <td className="px-4 py-2 text-right font-medium text-ink">
        <Money value={value} symbol={false} />
      </td>
    </tr>
  );
}

export default function ProfitAndLossPage() {
  const [range, setRange] = useState({
    start: toISODate(startOfMonth(new Date())),
    end: todayISO(),
  });
  const params = { start: range.start || undefined, end: range.end || undefined };

  const query = useQuery({
    queryKey: qk.reports.profitAndLoss(params),
    queryFn: () => reportsApi.profitAndLoss(params),
  });

  return (
    <ReportFrame
      eyebrow="Reports"
      title="Profit and loss"
      description="Income less expenses over the period, ending in the net profit or loss for the business."
      toolbar={<DateRangeBar value={range} onChange={setRange} />}
    >
      <QueryBoundary query={query} loadingLabel="Closing the books…">
        {(data) => {
          const isLoss = toDecimal(data.net_profit).isNegative();
          const isEmpty = data.income_lines.length === 0 && data.expense_lines.length === 0;

          return (
            <div className="flex flex-col gap-4">
              <RangeNote start={data.start} end={data.end} />

              {isEmpty ? (
                <Card>
                  <EmptyState
                    icon={<TrendingUp />}
                    title="Nothing to report"
                    description="There is no income or expense activity in the selected period."
                  />
                </Card>
              ) : (
                <Card className="overflow-hidden">
                  <table className="w-full border-collapse text-[13px]">
                    <thead>
                      <tr className="border-b border-line-strong bg-surface-muted">
                        <th className={`${TH} text-left`}>Particulars</th>
                        <th className={`${TH} text-right`}>Amount</th>
                      </tr>
                    </thead>
                    <tbody>
                      <SectionRow label="Income" />
                      {data.income_lines.map((line) => (
                        <tr key={line.account_id} className="border-b border-line last:border-0">
                          <td className="px-4 py-1.5 pl-8 text-ink-soft">
                            <span className="figure mr-1.5 text-[12px] text-faint">{line.code}</span>
                            {line.name}
                          </td>
                          <td className="px-4 py-1.5 text-right">
                            <Money value={line.amount} symbol={false} />
                          </td>
                        </tr>
                      ))}
                      <SubtotalRow label="Total income" value={data.total_income} />

                      <SectionRow label="Expenses" />
                      {data.expense_lines.map((line) => (
                        <tr key={line.account_id} className="border-b border-line last:border-0">
                          <td className="px-4 py-1.5 pl-8 text-ink-soft">
                            <span className="figure mr-1.5 text-[12px] text-faint">{line.code}</span>
                            {line.name}
                          </td>
                          <td className="px-4 py-1.5 text-right">
                            <Money value={line.amount} symbol={false} />
                          </td>
                        </tr>
                      ))}
                      <SubtotalRow label="Total expenses" value={data.total_expense} />
                    </tbody>
                    <tfoot>
                      <tr className="bg-surface-muted">
                        <td className="px-4 py-3 font-semibold text-ink">Net profit / (loss)</td>
                        <td className="px-4 py-3 text-right">
                          <Money
                            value={data.net_profit}
                            tone={isLoss ? "danger" : "success"}
                            className="text-[16px] font-semibold"
                          />
                        </td>
                      </tr>
                    </tfoot>
                  </table>
                </Card>
              )}
            </div>
          );
        }}
      </QueryBoundary>
    </ReportFrame>
  );
}
