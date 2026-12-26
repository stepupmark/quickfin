import { ChevronLeft, ChevronRight } from "lucide-react";

import { cn } from "@/lib/cn";

import { IconButton } from "./Button";

export interface PaginationProps {
  page: number;
  numPages: number;
  count: number;
  pageSize: number;
  onPageChange: (page: number) => void;
  onPageSizeChange?: (size: number) => void;
  className?: string;
}

const PAGE_SIZES = [25, 50, 100, 250];

/** Pagination bar for the `{count, num_pages, page, ...}` envelope. */
export function Pagination({
  page,
  numPages,
  count,
  pageSize,
  onPageChange,
  onPageSizeChange,
  className,
}: PaginationProps) {
  const first = count === 0 ? 0 : (page - 1) * pageSize + 1;
  const last = Math.min(page * pageSize, count);
  const canPrev = page > 1;
  const canNext = page < numPages;

  return (
    <div
      className={cn(
        "flex flex-col gap-2 border-t border-line bg-surface-muted px-3 py-2.5 text-[12.5px] text-muted sm:flex-row sm:items-center sm:justify-between",
        className,
      )}
    >
      <div className="flex items-center gap-3">
        <span>
          Showing <span className="figure text-ink-soft">{first}</span>
          {"\u2013"}
          <span className="figure text-ink-soft">{last}</span> of{" "}
          <span className="figure text-ink-soft">{count}</span>
        </span>
        {onPageSizeChange && (
          <label className="flex items-center gap-1.5">
            <span className="text-faint">Rows</span>
            <select
              value={pageSize}
              onChange={(event) => onPageSizeChange(Number(event.target.value))}
              className="figure h-7 rounded-sm border border-line bg-surface px-1.5 text-[12.5px] text-ink-soft focus:border-primary focus:outline-none"
            >
              {PAGE_SIZES.map((size) => (
                <option key={size} value={size}>
                  {size}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>

      <div className="flex items-center gap-1.5">
        <span className="mr-1">
          Page <span className="figure text-ink-soft">{numPages === 0 ? 0 : page}</span> of{" "}
          <span className="figure text-ink-soft">{numPages}</span>
        </span>
        <IconButton label="Previous page" size="sm" variant="outline" disabled={!canPrev} onClick={() => onPageChange(page - 1)}>
          <ChevronLeft />
        </IconButton>
        <IconButton label="Next page" size="sm" variant="outline" disabled={!canNext} onClick={() => onPageChange(page + 1)}>
          <ChevronRight />
        </IconButton>
      </div>
    </div>
  );
}
