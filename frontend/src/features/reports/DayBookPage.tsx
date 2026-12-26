import { useQuery } from "@tanstack/react-query";
import { startOfMonth } from "date-fns";
import { BookOpen } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { QueryBoundary } from "@/components/common/QueryBoundary";
import { ReportFrame } from "@/components/common/ReportFrame";
import { DateRangeBar, RangeNote } from "@/components/common/ReportFilters";
import { Badge } from "@/components/ui/Badge";
import { Card, CardBody } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/Feedback";
import { Money } from "@/components/ui/MoneyText";
import { reportsApi } from "@/features/reports/api";
import { qk } from "@/lib/api/queryKeys";
import { formatDate, toISODate, todayISO } from "@/lib/dates";
import { VOUCHER_TYPE_LABELS } from "@/lib/options";

const HEADER_CELL = "px-3 py-1.5 text-[11px] font-semibold uppercase tracking-[0.1em] text-muted";

export default function DayBookPage() {
  const [range, setRange] = useState({
    start: toISODate(startOfMonth(new Date())),
    end: todayISO(),
  });
  const params = { start: range.start || undefined, end: range.end || undefined };

  const query = useQuery({
    queryKey: qk.reports.dayBook(params),
    queryFn: () => reportsApi.dayBook(params),
  });

  return (
    <ReportFrame
      eyebrow="Reports"
      title="Day book"
      description="Every voucher in the period, in date order, with its full double entry shown beneath."
      toolbar={<DateRangeBar value={range} onChange={setRange} />}
    >
      <QueryBoundary query={query} loadingLabel="Reading the day book…">
        {(data) => (
          <div className="flex flex-col gap-5">
            <RangeNote start={data.start} end={data.end} />

            {data.rows.length === 0 ? (
              <Card>
                <EmptyState
                  icon={<BookOpen />}
                  title="No vouchers in this period"
                  description="Widen the date range, or post an entry to see it appear here."
                />
              </Card>
            ) : (
              <>
                <div className="flex flex-col gap-4">
                  {data.rows.map((row) => (
                    <Card key={row.entry_id} className="overflow-hidden">
                      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-line bg-surface-muted px-4 py-2.5">
                        <div className="flex flex-wrap items-center gap-2.5">
                          <Link
                            to={`/journal/${row.entry_id}`}
                            className="figure text-[13px] font-semibold text-primary hover:underline"
                          >
                            {row.entry_number}
                          </Link>
                          <span className="text-[13px] text-muted">{formatDate(row.entry_date)}</span>
                          <Badge tone="neutral">{VOUCHER_TYPE_LABELS[row.voucher_type]}</Badge>
                        </div>
                        <div className="flex items-center gap-5 text-[12.5px] text-muted">
                          <span className="flex items-center gap-1.5">
                            Dr <Money value={row.total_debit} symbol={false} tone="debit" />
                          </span>
                          <span className="flex items-center gap-1.5">
                            Cr <Money value={row.total_credit} symbol={false} tone="credit" />
                          </span>
                        </div>
                      </div>

                      {row.narration && (
                        <p className="border-b border-line px-4 py-2 text-[12.5px] leading-relaxed text-muted">
                          {row.narration}
                        </p>
                      )}

                      <table className="w-full border-collapse text-[13px]">
                        <thead>
                          <tr className="border-b border-line bg-surface-muted/50">
                            <th className={`${HEADER_CELL} text-left`}>Account</th>
                            <th className={`${HEADER_CELL} text-left`}>Description</th>
                            <th className={`${HEADER_CELL} text-right`}>Debit</th>
                            <th className={`${HEADER_CELL} text-right`}>Credit</th>
                          </tr>
                        </thead>
                        <tbody>
                          {row.lines.map((line, index) => (
                            <tr key={`${row.entry_id}-${index}`} className="border-b border-line last:border-0">
                              <td className="px-3 py-1.5 text-ink-soft">
                                <span className="figure text-[12px] text-faint">{line.account_code}</span> —{" "}
                                {line.account_name}
                              </td>
                              <td className="px-3 py-1.5 text-muted">{line.description || "—"}</td>
                              <td className="px-3 py-1.5 text-right">
                                <Money value={line.debit} symbol={false} tone="debit" dimZero />
                              </td>
                              <td className="px-3 py-1.5 text-right">
                                <Money value={line.credit} symbol={false} tone="credit" dimZero />
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </Card>
                  ))}
                </div>

                <Card>
                  <CardBody className="flex flex-wrap items-center justify-end gap-x-8 gap-y-3">
                    <div className="flex items-center gap-2">
                      <span className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted">
                        Total debit
                      </span>
                      <Money value={data.total_debit} tone="debit" className="text-[15px] font-semibold" />
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="text-[11px] font-semibold uppercase tracking-[0.12em] text-muted">
                        Total credit
                      </span>
                      <Money value={data.total_credit} tone="credit" className="text-[15px] font-semibold" />
                    </div>
                  </CardBody>
                </Card>
              </>
            )}
          </div>
        )}
      </QueryBoundary>
    </ReportFrame>
  );
}
