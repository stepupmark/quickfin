import type { UseQueryResult } from "@tanstack/react-query";
import type { ReactNode } from "react";

import { ErrorState, LoadingState } from "@/components/ui/Feedback";

export interface QueryBoundaryProps<T> {
  query: UseQueryResult<T, unknown>;
  children: (data: T) => ReactNode;
  loadingLabel?: string;
}

/**
 * The single gate every screen passes through: a spinner while loading, a
 * retryable error state when the server says no, then the real content. Keeps
 * each report/page from re-implementing the same three branches.
 */
export function QueryBoundary<T>({ query, children, loadingLabel = "Loading\u2026" }: QueryBoundaryProps<T>) {
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  if (query.isLoading || !query.data) return <LoadingState label={loadingLabel} />;
  return <>{children(query.data)}</>;
}
