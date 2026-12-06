import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useMe } from "../api/hooks";
import { Skeleton } from "../components/ui/Skeleton";

/**
 * Session + onboarding guard. `/onboarding` needs a session too, but stays
 * reachable while un-onboarded (no self-redirect), so there is no loop.
 */
export default function RequireAuth({ children }: { children: ReactNode }) {
  const { data: me, isError, isPending } = useMe();
  const { pathname } = useLocation();

  if (isPending)
    return (
      <div className="p-6" role="status">
        <Skeleton className="h-4 w-40" />
        <Skeleton className="mt-3 h-10 w-full" />
        <Skeleton className="mt-6 h-72 w-full rounded-2xl" />
        <span className="sr-only">Đang tải…</span>
      </div>
    );
  if (isError || !me) return <Navigate to="/login" replace />;

  const atOnboarding = pathname === "/onboarding";
  if (!me.onboarded && !atOnboarding) return <Navigate to="/onboarding" replace />;
  if (me.onboarded && atOnboarding) return <Navigate to="/" replace />;
  return <>{children}</>;
}
