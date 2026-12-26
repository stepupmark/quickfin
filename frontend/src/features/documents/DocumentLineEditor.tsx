import { Plus, Trash2 } from "lucide-react";

import { AccountSelect, HsnCodeSelect, TaxRateSelect } from "@/components/common/selects";
import { Button, IconButton } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Money } from "@/components/ui/MoneyText";

import type { DocumentLinePayload } from "./api";
import { lineTaxPreview, lineTaxableValue, useTaxRateMap } from "./shared";

/** A writable line plus a stable local key so React can track rows. */
export interface EditableLine extends DocumentLinePayload {
  key: string;
}

let lineSequence = 0;
function newLineKey(): string {
  lineSequence += 1;
  return `line-${lineSequence}`;
}

/** A fresh, empty line. Only the relevant account override is populated. */
export function makeLine(isSales: boolean): EditableLine {
  const line: EditableLine = {
    key: newLineKey(),
    item_name: "",
    description: "",
    hsn_code: "",
    quantity: "1.0000",
    uom: "NOS",
    unit_price: "0.0000",
    discount: "0.00",
    tax_rate: null,
  };
  if (isSales) line.revenue_account = null;
  else line.expense_account = null;
  return line;
}

/** Reduce a writable line back to the payload the API expects. */
export function toLinePayload(line: EditableLine): DocumentLinePayload {
  return {
    item_name: line.item_name,
    description: line.description || undefined,
    hsn_code: line.hsn_code || undefined,
    quantity: line.quantity || undefined,
    uom: line.uom || undefined,
    unit_price: line.unit_price || undefined,
    discount: line.discount || undefined,
    tax_rate: line.tax_rate || null,
    revenue_account: line.revenue_account ?? null,
    expense_account: line.expense_account ?? null,
  };
}

const TH = "whitespace-nowrap px-2.5 py-2 text-[10.5px] font-semibold uppercase tracking-[0.1em] text-muted";

export function DocumentLineEditor({
  lines,
  onChange,
  isSales,
}: {
  lines: EditableLine[];
  onChange: (lines: EditableLine[]) => void;
  isSales: boolean;
}) {
  const rates = useTaxRateMap();

  function patch(key: string, changes: Partial<EditableLine>) {
    onChange(lines.map((line) => (line.key === key ? { ...line, ...changes } : line)));
  }

  function remove(key: string) {
    onChange(lines.filter((line) => line.key !== key));
  }

  function add() {
    onChange([...lines, makeLine(isSales)]);
  }

  return (
    <div className="rounded-lg border border-line bg-surface shadow-card">
      <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-3">
        <div>
          <h3 className="text-[15px] font-semibold text-ink">Lines</h3>
          <p className="text-[12px] text-faint">
            Taxable and tax columns are a live preview — totals are confirmed on save.
          </p>
        </div>
        <Button type="button" variant="outline" size="sm" leftIcon={<Plus />} onClick={add}>
          Add line
        </Button>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-[13px]">
          <thead className="sticky top-0 z-10">
            <tr className="border-b border-line-strong bg-surface-muted">
              <th className={`${TH} text-left`} style={{ width: "2.25rem" }}>
                #
              </th>
              <th className={`${TH} text-left`} style={{ minWidth: "16rem" }}>
                Item
              </th>
              <th className={`${TH} text-left`} style={{ minWidth: "12rem" }}>
                HSN / SAC
              </th>
              <th className={`${TH} text-right`} style={{ width: "5.5rem" }}>
                Qty
              </th>
              <th className={`${TH} text-left`} style={{ width: "5rem" }}>
                UOM
              </th>
              <th className={`${TH} text-right`} style={{ width: "7rem" }}>
                Rate
              </th>
              <th className={`${TH} text-right`} style={{ width: "6rem" }}>
                Discount
              </th>
              <th className={`${TH} text-left`} style={{ minWidth: "11rem" }}>
                Tax rate
              </th>
              <th className={`${TH} text-left`} style={{ minWidth: "14rem" }}>
                Account override
              </th>
              <th className={`${TH} text-right`} style={{ width: "7rem" }}>
                Taxable <span className="text-faint normal-case">(preview)</span>
              </th>
              <th className={`${TH} text-right`} style={{ width: "6.5rem" }}>
                Tax <span className="text-faint normal-case">(preview)</span>
              </th>
              <th style={{ width: "2.5rem" }} />
            </tr>
          </thead>

          <tbody>
            {lines.length === 0 && (
              <tr>
                <td colSpan={12} className="px-4 py-10 text-center text-[13px] text-faint">
                  No lines yet — add the first item to this document.
                </td>
              </tr>
            )}

            {lines.map((line, index) => {
              const rate = line.tax_rate ? rates.get(line.tax_rate) : undefined;
              return (
                <tr key={line.key} className="border-b border-line align-top last:border-0">
                  <td className="px-2.5 py-2 pt-3 align-top figure text-[12.5px] text-faint">{index + 1}</td>

                  <td className="px-2.5 py-2">
                    <Input
                      className="h-8"
                      aria-label={`Item ${index + 1}`}
                      placeholder="Item name"
                      value={line.item_name}
                      onChange={(event) => patch(line.key, { item_name: event.target.value })}
                    />
                    <Input
                      className="mt-1.5 h-7 text-[12.5px]"
                      aria-label={`Description ${index + 1}`}
                      placeholder="Description (optional)"
                      value={line.description ?? ""}
                      onChange={(event) => patch(line.key, { description: event.target.value })}
                    />
                  </td>

                  <td className="px-2.5 py-2">
                    <HsnCodeSelect
                      className="h-8"
                      value={line.hsn_code ?? ""}
                      onChange={(value) => patch(line.key, { hsn_code: value })}
                      placeholder="HSN/SAC"
                    />
                  </td>

                  <td className="px-2.5 py-2">
                    <Input
                      className="figure h-8 text-right"
                      aria-label={`Quantity ${index + 1}`}
                      inputMode="decimal"
                      value={line.quantity ?? ""}
                      onChange={(event) => patch(line.key, { quantity: event.target.value })}
                    />
                  </td>

                  <td className="px-2.5 py-2">
                    <Input
                      className="h-8"
                      aria-label={`Unit of measure ${index + 1}`}
                      value={line.uom ?? ""}
                      onChange={(event) => patch(line.key, { uom: event.target.value })}
                    />
                  </td>

                  <td className="px-2.5 py-2">
                    <Input
                      className="figure h-8 text-right"
                      aria-label={`Unit price ${index + 1}`}
                      inputMode="decimal"
                      value={line.unit_price ?? ""}
                      onChange={(event) => patch(line.key, { unit_price: event.target.value })}
                    />
                  </td>

                  <td className="px-2.5 py-2">
                    <Input
                      className="figure h-8 text-right"
                      aria-label={`Discount ${index + 1}`}
                      inputMode="decimal"
                      value={line.discount ?? ""}
                      onChange={(event) => patch(line.key, { discount: event.target.value })}
                    />
                  </td>

                  <td className="px-2.5 py-2">
                    <TaxRateSelect
                      className="h-8"
                      value={line.tax_rate ?? ""}
                      onChange={(value) => patch(line.key, { tax_rate: value || null })}
                    />
                  </td>

                  <td className="px-2.5 py-2">
                    <AccountSelect
                      className="h-8"
                      value={isSales ? line.revenue_account ?? "" : line.expense_account ?? ""}
                      onChange={(value) =>
                        patch(
                          line.key,
                          isSales ? { revenue_account: value || null } : { expense_account: value || null },
                        )
                      }
                      accountType={isSales ? "INCOME" : "EXPENSE"}
                      placeholder="Default account"
                    />
                  </td>

                  <td className="px-2.5 py-2 pt-3 text-right">
                    <Money value={lineTaxableValue(line)} symbol={false} />
                  </td>

                  <td className="px-2.5 py-2 pt-3 text-right">
                    <Money value={lineTaxPreview(line, rate)} symbol={false} dimZero />
                  </td>

                  <td className="px-2.5 py-2 pt-2 text-right">
                    <IconButton
                      type="button"
                      label={`Remove line ${index + 1}`}
                      size="sm"
                      variant="ghost"
                      onClick={() => remove(line.key)}
                    >
                      <Trash2 />
                    </IconButton>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <div className="border-t border-line px-4 py-2.5">
        <Button type="button" variant="ghost" size="sm" leftIcon={<Plus />} onClick={add}>
          Add line
        </Button>
      </div>
    </div>
  );
}
