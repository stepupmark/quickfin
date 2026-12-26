import {
  endOfMonth,
  endOfQuarter,
  endOfYear,
  startOfMonth,
  startOfQuarter,
  startOfYear,
  subDays,
} from "date-fns";
import { RotateCcw } from "lucide-react";
import type { ReactNode } from "react";

import { IconButton } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { Input } from "@/components/ui/Input";
import { toISODate } from "@/lib/dates";

export interface DateRangeValue {
  start: string;
  end: string;
}

export interface DateRangeBarProps {
  value: DateRangeValue;
  onChange: (value: DateRangeValue) => void;
  /** Extra controls (account picker, party picker) placed after the dates. */
  children?: ReactNode;
  /** Show the quick-range presets. Default true. */
  presets?: boolean;
  /** Label for the second field; "To" for ranges, "As on" for as-of reports. */
  endLabel?: string;
  /** Hide the "from" field entirely (purely as-of reports). */
  asOfOnly?: boolean;
}

const PRESETS: { label: string; range: () => DateRangeValue }[] = [
  { label: "This month", range: () => ({ start: toISODate(startOfMonth(new Date())), end: toISODate(endOfMonth(new Date())) }) },
  { label: "This quarter", range: () => ({ start: toISODate(startOfQuarter(new Date())), end: toISODate(endOfQuarter(new Date())) }) },
  { label: "This year", range: () => ({ start: toISODate(startOfYear(new Date())), end: toISODate(endOfYear(new Date())) }) },
  { label: "Last 30 days", range: () => ({ start: toISODate(subDays(new Date(), 30)), end: toISODate(new Date()) }) },
];

/**
 * The shared filter bar for date-driven reports. Extra pickers (account, party)
 * are passed as children so each report keeps its own vocabulary.
 */
export function DateRangeBar({ value, onChange, children, presets = true, endLabel = "To", asOfOnly }: DateRangeBarProps) {
  return (
    <div className="flex flex-wrap items-end gap-3">
      {!asOfOnly && (
        <Field label="From" className="w-[10.5rem]">
          <Input
            type="date"
            value={value.start}
            max={value.end || undefined}
            onChange={(event) => onChange({ ...value, start: event.target.value })}
          />
        </Field>
      )}

      <Field label={endLabel} className="w-[10.5rem]">
        <Input
          type="date"
          value={value.end}
          min={value.start || undefined}
          onChange={(event) => onChange({ ...value, end: event.target.value })}
        />
      </Field>

      {children}

      {presets && (
        <div className="flex flex-wrap items-center gap-1.5 pb-[1px]">
          {PRESETS.map((preset) => (
            <button
              key={preset.label}
              type="button"
              onClick={() => onChange(preset.range())}
              className="rounded-full border border-line bg-surface px-2.5 py-1 text-[12px] font-medium text-muted transition-colors hover:border-line-strong hover:text-ink"
            >
              {preset.label}
            </button>
          ))}
          <IconButton
            label="Reset dates"
            size="sm"
            variant="ghost"
            onClick={() => onChange({ start: "", end: "" })}
          >
            <RotateCcw />
          </IconButton>
        </div>
      )}
    </div>
  );
}

/** A small, restrained label for the report's data window, used above figures. */
export function RangeNote({ start, end, asOf }: { start?: string | null; end?: string | null; asOf?: string | null }) {
  if (asOf !== undefined) {
    return (
      <p className="text-[12px] text-muted">
        As on <span className="figure text-ink-soft">{asOf ?? "\u2014"}</span>
      </p>
    );
  }
  if (!start && !end) return <p className="text-[12px] text-muted">All dates</p>;
  return (
    <p className="text-[12px] text-muted">
      <span className="figure text-ink-soft">{start ?? "\u2014"}</span> to{" "}
      <span className="figure text-ink-soft">{end ?? "\u2014"}</span>
    </p>
  );
}
