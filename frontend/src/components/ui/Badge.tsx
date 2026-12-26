import type { HTMLAttributes, ReactNode } from "react";

import { cn } from "@/lib/cn";

export type BadgeTone = "neutral" | "primary" | "success" | "warning" | "danger" | "info" | "accent" | "debit" | "credit";

const TONES: Record<BadgeTone, string> = {
  neutral: "bg-paper-sunk text-muted border-line",
  primary: "bg-primary-soft text-primary border-primary/20",
  success: "bg-success-soft text-success border-success/20",
  warning: "bg-warning-soft text-warning border-warning/25",
  danger: "bg-danger-soft text-danger border-danger/20",
  info: "bg-info-soft text-info border-info/20",
  accent: "bg-accent-soft text-warning border-accent/30",
  debit: "bg-info-soft text-debit border-debit/20",
  credit: "bg-[#f3ebf6] text-credit border-credit/20",
};

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  tone?: BadgeTone;
  dot?: boolean;
  children: ReactNode;
}

export function Badge({ tone = "neutral", dot, className, children, ...props }: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11px] font-medium uppercase tracking-wide",
        TONES[tone],
        className,
      )}
      {...props}
    >
      {dot && <span className="h-1.5 w-1.5 rounded-full bg-current opacity-70" />}
      {children}
    </span>
  );
}

/* --- Domain status pills -------------------------------------------------- */

const STATUS_TONES: Record<string, BadgeTone> = {
  draft: "neutral",
  posted: "success",
  void: "danger",
  voided: "danger",
  reversed: "danger",
  paid: "success",
  partly_paid: "warning",
  partially_paid: "warning",
  unpaid: "neutral",
  open: "success",
  soft_locked: "warning",
  locked: "info",
  closed: "neutral",
  active: "success",
  inactive: "neutral",
  pending: "warning",
  sent: "info",
  partially_allocated: "warning",
  fully_allocated: "success",
};

/** "PARTIALLY_PAID" -> "Partially Paid" */
export function humanizeStatus(status: string | null | undefined): string {
  if (!status) return "\u2014";
  return status
    .toLowerCase()
    .split("_")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

export interface StatusPillProps {
  status: string | null | undefined;
  className?: string;
  /** Override the inferred tone. */
  tone?: BadgeTone;
  /** Override the inferred label. */
  label?: ReactNode;
}

/**
 * Renders a domain status. Void documents are struck through, which is exactly
 * how an accountant expects a cancelled voucher to look on a register.
 */
export function StatusPill({ status, className, tone, label }: StatusPillProps) {
  const key = (status ?? "").toLowerCase();
  const resolvedTone = tone ?? STATUS_TONES[key] ?? "neutral";
  const isVoid = key === "void" || key === "voided" || key === "reversed";

  return (
    <Badge tone={resolvedTone} dot className={cn(isVoid && "line-through decoration-1", className)}>
      {label ?? humanizeStatus(status)}
    </Badge>
  );
}
