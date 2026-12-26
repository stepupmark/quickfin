import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

export interface PageHeaderProps {
  title: ReactNode;
  /** A short eyebrow above the title, e.g. "Masters" or "Reports". */
  eyebrow?: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  /** A row of filters/tabs rendered below the header. */
  toolbar?: ReactNode;
  className?: string;
}

/** The masthead of every screen: an eyebrow, a serif title and an action rail. */
export function PageHeader({ title, eyebrow, description, actions, toolbar, className }: PageHeaderProps) {
  return (
    <div className={cn("flex flex-col gap-4", className)}>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          {eyebrow && (
            <div className="mb-1 text-[11px] font-semibold uppercase tracking-[0.18em] text-accent">{eyebrow}</div>
          )}
          <h1 className="font-display text-[24px] font-semibold leading-tight text-ink">{title}</h1>
          {description && <p className="mt-1 max-w-2xl text-[13px] leading-relaxed text-muted">{description}</p>}
        </div>
        {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
      </div>
      {toolbar && <div className="flex flex-wrap items-center gap-2">{toolbar}</div>}
    </div>
  );
}
