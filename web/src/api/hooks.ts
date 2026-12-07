import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "./client";
import type {
  CatalogOut,
  CountsOut,
  CurrentStateOut,
  GoalInput,
  GoalOut,
  GradeOut,
  LookupOut,
  QueueOut,
  SectionItemsOut,
  SuspendedListOut,
  UserOut,
} from "./types";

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

/** Cards inside a Section (hand-pick candidates). Disabled while sectionId is null. */
export const useSectionItems = (sectionId: string | null) =>
  useQuery({
    queryKey: ["section-items", sectionId],
    queryFn: () => apiFetch<SectionItemsOut>(`/api/catalog/sections/${sectionId}/items`),
    enabled: !!sectionId,
  });

export function useSetGoal() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: GoalInput) =>
      apiFetch<GoalOut>("/api/goals", { method: "POST", body }),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["goal", "current"] });
      void qc.invalidateQueries({ queryKey: ["catalog"] });
    },
  });
}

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

export interface QueueParams {
  book?: string;
  section?: string;
  /** Restrict the queue to one card group (e.g. "collocation", "sentence"). */
  group?: string;
  limit?: number;
}

export interface GradeInput {
  card_id: string;
  rating: number;
  duration_ms?: number;
}

/** Session queue: fetched once per mount (refetch is explicit on remount). */
export const useQueue = (params: QueueParams) =>
  useQuery({
    queryKey: ["queue", params],
    queryFn: () => {
      const qs = new URLSearchParams();
      if (params.book) qs.set("book", params.book);
      if (params.section) qs.set("section", params.section);
      if (params.group) qs.set("group", params.group);
      if (params.limit !== undefined) qs.set("limit", String(params.limit));
      const s = qs.toString();
      return apiFetch<QueueOut>(`/api/review/queue${s ? `?${s}` : ""}`);
    },
    staleTime: Infinity,
  });

export function useGrade() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (g: GradeInput) => apiFetch<GradeOut>("/api/review/grade", { method: "POST", body: g }),
    onSuccess: () => {
      // Fire-and-forget: refresh Home in the background; never touches the ["queue"] cache.
      void qc.invalidateQueries({ queryKey: ["counts"] });
      void qc.invalidateQueries({ queryKey: ["catalog"] });
      void qc.invalidateQueries({ queryKey: ["goal", "current"] });
    },
  });
}

export interface SuspendInput {
  card_id: string;
}

/** POST /review/suspend — marks the card as "Biết rồi" (never due again). No rating, no goal credit. */
export function useSuspend() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (s: SuspendInput) => apiFetch<{ ok: boolean }>("/api/review/suspend", { method: "POST", body: s }),
    onSuccess: () => {
      // Fire-and-forget: suspended cards vanish from future queues and Home counts.
      void qc.invalidateQueries({ queryKey: ["counts"] });
      void qc.invalidateQueries({ queryKey: ["catalog"] });
    },
  });
}

/** Lazy dictionary lookup; disabled while `word` is null. */
export const useLookup = (word: string | null) =>
  useQuery({
    queryKey: ["lookup", word],
    queryFn: () => apiFetch<LookupOut>(`/api/dictionary/lookup?q=${encodeURIComponent(word ?? "")}`),
    enabled: !!word,
    staleTime: 24 * 60 * 60 * 1000,
  });

/** POST /me/reset-progress — danger zone: wipe all study history. Clears ALL caches on success. */
export function useResetProgress() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () =>
      apiFetch<{ ok: boolean }>("/api/me/reset-progress", { method: "POST", body: { confirm: "Confirm" } }),
    onSuccess: () => {
      qc.clear();
    },
  });
}

// --- Study UX v2: suspended cards ("Biết rồi") ---

export const useSuspendedList = () =>
  useQuery({
    queryKey: ["suspended"],
    queryFn: () => apiFetch<SuspendedListOut>("/api/review/suspended"),
  });

/** POST /review/unsuspend — puts a "Biết rồi" card back into the deck. */
export function useUnsuspend() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (s: SuspendInput) =>
      apiFetch<{ ok: boolean }>("/api/review/unsuspend", { method: "POST", body: s }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["suspended"] });
      void qc.invalidateQueries({ queryKey: ["counts"] });
      void qc.invalidateQueries({ queryKey: ["catalog"] });
    },
  });
}
