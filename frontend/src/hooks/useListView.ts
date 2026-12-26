import { useCallback, useMemo, useState } from "react";

import type { SortDirection } from "@/components/ui/DataTable";
import { useDebouncedValue } from "@/hooks/useDebouncedValue";
import type { ListParams } from "@/lib/api/types";

export interface ListViewState {
  page: number;
  setPage: (page: number) => void;
  pageSize: number;
  setPageSize: (size: number) => void;
  search: string;
  setSearch: (value: string) => void;
  sortKey: string | undefined;
  sortDir: SortDirection | undefined;
  onSortChange: (key: string, dir: SortDirection) => void;
  filters: Record<string, string>;
  setFilter: (key: string, value: string) => void;
  resetFilters: () => void;
  /** Query params ready for TanStack Query and the API client. */
  params: ListParams;
  /** Convenience for `<Pagination>` and `<DataTable>`. */
  isFiltered: boolean;
}

export interface UseListViewOptions {
  initialPageSize?: number;
  /** Filters whose initial value should always be sent (e.g. a status). */
  initialFilters?: Record<string, string>;
}

/**
 * The single source of list-table state: paging, search, sorting and filters,
 * compiled into the `ListParams` the API expects. Changing search or a filter
 * resets to page 1 so the user never lands on an empty page.
 */
export function useListView(options: UseListViewOptions = {}): ListViewState {
  const { initialPageSize = 50, initialFilters = {} } = options;

  const [page, setPage] = useState(1);
  const [pageSize, setPageSizeState] = useState(initialPageSize);
  const [search, setSearchState] = useState("");
  const [sort, setSort] = useState<{ key: string; dir: SortDirection } | null>(null);
  const [filters, setFilters] = useState<Record<string, string>>(initialFilters);

  const debouncedSearch = useDebouncedValue(search, 300);

  const setSearch = useCallback((value: string) => {
    setSearchState(value);
    setPage(1);
  }, []);

  const setPageSize = useCallback((size: number) => {
    setPageSizeState(size);
    setPage(1);
  }, []);

  const setFilter = useCallback((key: string, value: string) => {
    setFilters((previous) => {
      const next = { ...previous };
      if (!value) delete next[key];
      else next[key] = value;
      return next;
    });
    setPage(1);
  }, []);

  const resetFilters = useCallback(() => {
    setFilters(initialFilters);
    setSearchState("");
    setPage(1);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const onSortChange = useCallback((key: string, dir: SortDirection) => {
    setSort((previous) => (previous?.key === key && previous.dir === dir ? null : { key, dir }));
    setPage(1);
  }, []);

  const params = useMemo<ListParams>(() => {
    const built: ListParams = {
      page,
      page_size: pageSize,
      ...filters,
    };
    if (debouncedSearch) built.search = debouncedSearch;
    if (sort) built.ordering = sort.dir === "desc" ? `-${sort.key}` : sort.key;
    return built;
  }, [page, pageSize, filters, debouncedSearch, sort]);

  const isFiltered = Boolean(debouncedSearch) || Object.keys(filters).length > 0;

  return {
    page,
    setPage,
    pageSize,
    setPageSize,
    search,
    setSearch,
    sortKey: sort?.key,
    sortDir: sort?.dir,
    onSortChange,
    filters,
    setFilter,
    resetFilters,
    params,
    isFiltered,
  };
}
