import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { useMe } from "../api/hooks";

/**
 * Session + onboarding guard. `/onboarding` needs a session too, but stays
 * reachable while un-onboarded (no self-redirect), so there is no loop.
 */
export default function RequireAuth({ children }: { children: ReactNode }) {
  const { data: me, isError, isPending } = useMe();
  const { pathname } = useLocation();

  if (isPending) return <p className="p-6 text-gray-500">Đang tải…</p>;
  if (isError || !me) return <Navigate to="/login" replace />;

  const atOnboarding = pathname === "/onboarding";
  if (!me.onboarded && !atOnboarding) return <Navigate to="/onboarding" replace />;
  if (me.onboarded && atOnboarding) return <Navigate to="/" replace />;
  return <>{children}</>;
}
