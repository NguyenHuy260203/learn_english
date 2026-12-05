import { QueryCache, QueryClient } from "@tanstack/react-query";
import { ApiError } from "./client";

/**
 * Builds a QueryClient whose cache reacts to a 401 on any protected query by
 * invalidating ["me"]; RequireAuth then sees useMe fail and redirects to /login.
 * The ["me"] query itself is skipped, so the refetch's own 401 cannot loop.
 */
export function createQueryClient(): QueryClient {
  // Assigned right after construction; onError only runs later, so never stale.
  let client: QueryClient;
  const cache = new QueryCache({
    onError: (error, query) => {
      if (error instanceof ApiError && error.status === 401 && query.queryKey[0] !== "me") {
        void client.invalidateQueries({ queryKey: ["me"] });
      }
    },
  });
  client = new QueryClient({
    queryCache: cache,
    defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } },
  });
  return client;
}

export const queryClient = createQueryClient();
