import { useQuery } from "@tanstack/react-query";
import { startOfMonth } from "date-fns";
import { useState } from "react";

import { QueryBoundary } from "@/components/common/QueryBoundary";
import { ReportFrame } from "@/components/common/ReportFrame";
import { DateRangeBar, RangeNote } from "@/components/common/ReportFilters";
import { Card, CardBody, CardHeader, CardTitle } from "@/components/ui/Card";
import { Money } from "@/components/ui/MoneyText";
import { reportsApi } from "@/features/reports/api";
import { qk } from "@/lib/api/queryKeys";
import { toISODate, todayISO } from "@/lib/dates";
import { toDecimal } from "@/lib/money";

const TH = "px-3 py-2 text-[11px] font-semibold uppercase tracking-[0.1em] text-muted";

export default function Gstr3bPage() {
  const [range, setRange] = useState({
    start: toISODate(startOfMonth(new Date())),
    end: todayISO(),
  });
  const params = { start: range.start || undefined, end: range.end || undefined };

  const query = useQuery({
    queryKey: qk.reports.gstr3b(params),
    queryFn: () => reportsApi.gstr3b(params),
  });

  return (
    <ReportFrame
      eyebrow="Reports"
      title="GSTR-3B summary"
      description="Outward tax, available input credit and the tax payable, presented across the three return heads."
      toolbar={<DateRangeBar value={range} onChange={setRange} />}
    >
      <QueryBoundary query={query} loadingLabel="Preparing GSTR-3B…">
        {(data) => {
          const owes = toDecimal(data.tax_payable.total).greaterThan(0);

          return (
            <div className="flex flex-col gap-4">
              <RangeNote start={data.start} end={data.end} />

              <Card className="overflow-hidden">
                <CardHeader>
                  <CardTitle>Return heads</CardTitle>
                </CardHeader>
                <table className="w-full border-collapse text-[13px]">
                  <thead>
                    <tr className="border-b border-line-strong bg-surface-muted">
                      <th className={`${TH} text-left`}>Head</th>
                      <th className={`${TH} text-right`}>Taxable value</th>
                      <th className={`${TH} text-right`}>IGST</th>
                      <th className={`${TH} text-right`}>CGST</th>
                      <th className={`${TH} text-right`}>SGST</th>
                      <th className={`${TH} text-right`}>Cess</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr className="border-b border-line">
                      <td className="px-3 py-2 text-ink-soft">3.1 Outward taxable supplies</td>
                      <td className="px-3 py-2 text-right">
                        <Money value={data.outward_taxable_supplies.taxable_value} symbol={false} dimZero />
                      </td>
                      <td className="px-3 py-2 text-right">
                        <Money value={data.outward_taxable_supplies.igst} symbol={false} dimZero />
                      </td>
                      <td className="px-3 py-2 text-right">
                        <Money value={data.outward_taxable_supplies.cgst} symbol={false} dimZero />
                      </td>
                      <td className="px-3 py-2 text-right">
                        <Money value={data.outward_taxable_supplies.sgst} symbol={false} dimZero />
                      </td>
                      <td className="px-3 py-2 text-right">
                        <Money value={data.outward_taxable_supplies.cess} symbol={false} dimZero />
                      </td>
                    </tr>
                    <tr className="border-b border-line">
                      <td className="px-3 py-2 text-ink-soft">4. ITC available</td>
                      <td className="px-3 py-2 text-right text-faint">—</td>
                      <td className="px-3 py-2 text-right">
                        <Money value={data.itc_available.igst} symbol={false} dimZero />
                      </td>
                      <td className="px-3 py-2 text-right">
                        <Money value={data.itc_available.cgst} symbol={false} dimZero />
                      </td>
                      <td className="px-3 py-2 text-right">
                        <Money value={data.itc_available.sgst} symbol={false} dimZero />
                      </td>
                      <td className="px-3 py-2 text-right">
                        <Money value={data.itc_available.cess} symbol={false} dimZero />
                      </td>
                    </tr>
                    <tr className="last:border-0">
                      <td className="px-3 py-2 text-ink-soft">5. Tax payable</td>
                      <td className="px-3 py-2 text-right text-faint">—</td>
                      <td className="px-3 py-2 text-right">
                        <Money value={data.tax_payable.igst} symbol={false} dimZero />
                      </td>
                      <td className="px-3 py-2 text-right">
                        <Money value={data.tax_payable.cgst} symbol={false} dimZero />
                      </td>
                      <td className="px-3 py-2 text-right">
                        <Money value={data.tax_payable.sgst} symbol={false} dimZero />
                      </td>
                      <td className="px-3 py-2 text-right">
                        <Money value={data.tax_payable.cess} symbol={false} dimZero />
                      </td>
                    </tr>
                  </tbody>
                </table>
              </Card>

              <Card>
                <CardBody className="flex flex-wrap items-center justify-between gap-4">
                  <div className="min-w-0">
                    <div className="text-[11px] font-semibold uppercase tracking-[0.14em] text-faint">
                      Total tax payable
                    </div>
                    <p className="mt-1 text-[12.5px] text-muted">
                      {owes
                        ? "Net of input credit, this is the amount payable for the period."
                        : "No net tax is payable for the period."}
                    </p>
                  </div>
                  <Money
                    value={data.tax_payable.total}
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
