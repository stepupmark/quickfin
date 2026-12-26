import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

export interface DetailItem {
  label: ReactNode;
  value: ReactNode;
  /** Span both columns when the value is long (addresses, narrations). */
  wide?: boolean;
}

/** A two-column definition grid for the header of a detail screen. */
export function DetailList({ items, className }: { items: DetailItem[]; className?: string }) {
  return (
    <dl className={cn("grid grid-cols-1 gap-x-8 gap-y-4 sm:grid-cols-2", className)}>
      {items.map((item, index) => (
        <div key={index} className={cn("min-w-0", item.wide && "sm:col-span-2")}>
          <dt className="text-[11px] font-semibold uppercase tracking-[0.12em] text-faint">{item.label}</dt>
          <dd className="mt-0.5 text-[13.5px] text-ink-soft">{item.value}</dd>
        </div>
      ))}
    </dl>
  );
}

/** A label/value pair on one line — for tight strips inside a card. */
export function DetailRow({ label, children }: { label: ReactNode; children: ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-4 py-1.5">
      <dt className="text-[13px] text-muted">{label}</dt>
      <dd className="text-[13.5px] font-medium text-ink">{children}</dd>
    </div>
  );
}
