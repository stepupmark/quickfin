import { ArrowDown, ArrowUp, ChevronsUpDown } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

import { TableSkeleton } from "./Feedback";

export type SortDirection = "asc" | "desc";

export interface DataTableColumn<T> {
  /** Unique id for the column (used for sorting keys). */
  id: string;
  header: ReactNode;
  cell: (row: T) => ReactNode;
  align?: "left" | "right" | "center";
  /** Extra classes for both header and body cells. */
  className?: string;
  /** Fixed width (any CSS length). */
  width?: string;
  /** Allow this column to drive server-side ordering. */
  sortable?: boolean;
  /** Hide on narrow screens. */
  hideBelow?: "sm" | "md" | "lg" | "xl";
}

export interface DataTableProps<T> {
  columns: DataTableColumn<T>[];
  rows: T[];
  getRowId: (row: T) => string;
  loading?: boolean;
  empty?: ReactNode;
  onRowClick?: (row: T) => void;
  dense?: boolean;
  /** Server-side sort state. */
  sortKey?: string;
  sortDir?: SortDirection;
  onSortChange?: (key: string, dir: SortDirection) => void;
  /** An optional totals row rendered in <tfoot>. */
  footer?: ReactNode;
  className?: string;
  /** Freeze the header while the body scrolls. */
  stickyHeader?: boolean;
}

const ALIGN: Record<NonNullable<DataTableColumn<unknown>["align"]>, string> = {
  left: "text-left",
  right: "text-right",
  center: "text-center",
};

const HIDE: Record<NonNullable<DataTableColumn<unknown>["hideBelow"]>, string> = {
  sm: "hidden sm:table-cell",
  md: "hidden md:table-cell",
  lg: "hidden lg:table-cell",
  xl: "hidden xl:table-cell",
};

/**
 * The one table in the app. Columns are pure config; rows are whatever the API
 * returned. Sorting is server-side: the header only reports intent.
 */
export function DataTable<T>({
  columns,
  rows,
  getRowId,
  loading = false,
  empty,
  onRowClick,
  dense = false,
  sortKey,
  sortDir,
  onSortChange,
  footer,
  className,
  stickyHeader = false,
}: DataTableProps<T>) {
  const cellPadding = dense ? "px-3 py-1.5" : "px-3 py-2.5";
  const isEmpty = !loading && rows.length === 0;

  function toggleSort(column: DataTableColumn<T>) {
    if (!column.sortable || !onSortChange) return;
    const nextDir: SortDirection = sortKey === column.id && sortDir === "asc" ? "desc" : "asc";
    onSortChange(column.id, nextDir);
  }

  return (
    <div className={cn("w-full overflow-x-auto", className)}>
      <table className="w-full border-collapse text-[13px]">
        <thead className={cn(stickyHeader && "sticky top-0 z-10")}>
          <tr className="border-b border-line-strong bg-surface-muted">
            {columns.map((column) => {
              const isActive = sortKey === column.id;
              return (
                <th
                  key={column.id}
                  scope="col"
                  style={column.width ? { width: column.width } : undefined}
                  className={cn(
                    "whitespace-nowrap bg-surface-muted px-3 py-2 text-[11px] font-semibold uppercase tracking-[0.1em] text-muted",
                    ALIGN[column.align ?? "left"],
                    column.hideBelow && HIDE[column.hideBelow],
                    column.sortable && "cursor-pointer select-none hover:text-ink",
                    column.className,
                  )}
                  onClick={() => toggleSort(column)}
                  aria-sort={isActive ? (sortDir === "asc" ? "ascending" : "descending") : undefined}
                >
                  <span className={cn("inline-flex items-center gap-1", column.align === "right" && "flex-row-reverse")}>
                    {column.header}
                    {column.sortable &&
                      (isActive ? (
                        sortDir === "asc" ? (
                          <ArrowUp className="h-3 w-3 text-primary" />
                        ) : (
                          <ArrowDown className="h-3 w-3 text-primary" />
                        )
                      ) : (
                        <ChevronsUpDown className="h-3 w-3 text-faint/70" />
                      ))}
                  </span>
                </th>
              );
            })}
          </tr>
        </thead>

        <tbody>
          {loading && <TableSkeleton rows={8} cols={columns.length} />}

          {isEmpty &&
            empty && (
              <tr>
                <td colSpan={columns.length} className="p-0">
                  {empty}
                </td>
              </tr>
            )}

          {!loading &&
            rows.map((row) => (
              <tr
                key={getRowId(row)}
                onClick={onRowClick ? () => onRowClick(row) : undefined}
                className={cn(
                  "border-b border-line transition-colors last:border-0",
                  onRowClick && "cursor-pointer hover:bg-primary-soft/40",
                )}
              >
                {columns.map((column) => (
                  <td
                    key={column.id}
                    className={cn(
                      cellPadding,
                      ALIGN[column.align ?? "left"],
                      "align-middle text-ink-soft",
                      column.hideBelow && HIDE[column.hideBelow],
                      column.className,
                    )}
                  >
                    {column.cell(row)}
                  </td>
                ))}
              </tr>
            ))}
        </tbody>

        {footer && (
          <tfoot className="border-t-2 border-line-strong bg-surface-muted font-medium text-ink">{footer}</tfoot>
        )}
      </table>
    </div>
  );
}
