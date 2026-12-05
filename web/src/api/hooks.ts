import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "./client";
import type { CatalogOut, CountsOut, CurrentStateOut, UserOut } from "./types";

export interface Credentials {
  email: string;
  password: string;
}

export const useMe = () =>
  useQuery({ queryKey: ["me"], queryFn: () => apiFetch<UserOut>("/api/me") });

export const useCatalog = () =>
  useQuery({ queryKey: ["catalog"], queryFn: () => apiFetch<CatalogOut>("/api/catalog") });

export const useCounts = () =>
  useQuery({ queryKey: ["counts"], queryFn: () => apiFetch<CountsOut>("/api/review/counts") });

export const useGoalCurrent = () =>
  useQuery({
    queryKey: ["goal", "current"],
    queryFn: () => apiFetch<CurrentStateOut>("/api/goals/current"),
  });

// Mutations use the QueryClient from context (so tests with their own client work).
function useAuthMutation(path: "/api/auth/login" | "/api/auth/register") {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (c: Credentials) => apiFetch<UserOut>(path, { method: "POST", body: c }),
    onSuccess: async (user) => {
      qc.setQueryData(["me"], user);
      await qc.invalidateQueries({ queryKey: ["me"] });
    },
  });
}

export const useLogin = () => useAuthMutation("/api/auth/login");
export const useRegister = () => useAuthMutation("/api/auth/register");

export function useLogout() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => apiFetch<null>("/api/auth/logout", { method: "POST" }),
    onSuccess: () => {
      qc.clear();
    },
  });
}

export function usePaceMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (pace: string) => apiFetch<UserOut>("/api/me/pace", { method: "PATCH", body: { pace } }),
    onSuccess: (user) => {
      qc.setQueryData(["me"], user);
    },
  });
}
