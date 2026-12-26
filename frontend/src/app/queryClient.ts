import { QueryClient } from "@tanstack/react-query";

import { ApiError } from "@/lib/errors";

/**
 * One cache for the whole app. Reads are cached and deduplicated; writes
 * invalidate explicitly. 4xx responses are never retried (the request is wrong,
 * not the network), and mutations are never auto-retried because the books are
 * the one place a duplicate would be expensive — idempotency keys cover retries
 * the user chooses to make.
 */
export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      gcTime: 5 * 60_000,
      refetchOnWindowFocus: false,
      retry: (failureCount, error) => {
        if (error instanceof ApiError && error.status >= 400 && error.status < 500) return false;
        return failureCount < 2;
      },
    },
    mutations: {
      retry: 0,
    },
  },
});
