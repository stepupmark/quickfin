import type { HTMLAttributes, ReactNode } from "react";

import { cn } from "@/lib/cn";

export function Card({ className, children, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn("rounded-lg border border-line bg-surface shadow-card", className)}
      {...props}
    >
      {children}
    </div>
  );
}

export function CardHeader({ className, children, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={cn("flex items-center justify-between gap-3 border-b border-line px-4 py-3", className)} {...props}>
      {children}
    </div>
  );
}

export function CardTitle({ className, children, ...props }: HTMLAttributes<HTMLHeadingElement>) {
  return (
    <h3 className={cn("text-[15px] font-semibold text-ink", className)} {...props}>
      {children}
    </h3>
  );
}

export function CardBody({ className, children, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={cn("p-4", className)} {...props}>
      {children}
    </div>
  );
}

export function CardFooter({ className, children, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={cn("flex items-center justify-end gap-2 border-t border-line px-4 py-3", className)} {...props}>
      {children}
    </div>
  );
}

export interface StatTileProps {
  label: ReactNode;
  value: ReactNode;
  sub?: ReactNode;
  tone?: "neutral" | "success" | "danger" | "warning" | "primary";
  icon?: ReactNode;
  className?: string;
}

const TILE_TONES: Record<NonNullable<StatTileProps["tone"]>, string> = {
  neutral: "text-ink",
  success: "text-success",
  danger: "text-danger",
  warning: "text-warning",
  primary: "text-primary",
};

/** A single headline figure. Numbers are always tabular (mono). */
export function StatTile({ label, value, sub, tone = "neutral", icon, className }: StatTileProps) {
  return (
    <div className={cn("rounded-lg border border-line bg-surface p-4 shadow-card", className)}>
      <div className="flex items-start justify-between gap-2">
        <span className="text-[11px] font-semibold uppercase tracking-[0.12em] text-faint">{label}</span>
        {icon && <span className="text-faint [&>svg]:h-4 [&>svg]:w-4">{icon}</span>}
      </div>
      <div className={cn("mt-2 figure text-[22px] font-semibold leading-tight", TILE_TONES[tone])}>{value}</div>
      {sub && <div className="mt-1 text-[12px] text-muted">{sub}</div>}
    </div>
  );
}
