import { describe, it, expect } from "vitest";
import { http, HttpResponse } from "msw";
import { server } from "../test/server";
import { apiFetch, ApiError } from "./client";

describe("apiFetch", () => {
  it("returns parsed JSON on 200", async () => {
    server.use(http.get("/api/x", () => HttpResponse.json({ a: 1 })));
    await expect(apiFetch("/api/x")).resolves.toEqual({ a: 1 });
  });

  it("returns null on 204", async () => {
    server.use(http.post("/api/auth/logout", () => new HttpResponse(null, { status: 204 })));
    await expect(apiFetch("/api/auth/logout", { method: "POST" })).resolves.toBeNull();
  });

  it("throws ApiError with status 401 and detail message", async () => {
    server.use(http.get("/api/me", () => HttpResponse.json({ detail: "Not authenticated" }, { status: 401 })));
    const err: ApiError = (await apiFetch<unknown>("/api/me").catch((e: unknown) => e)) as ApiError;
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(401);
    expect(err.message).toBe("Not authenticated");
  });

  it("throws ApiError with status 429", async () => {
    server.use(http.post("/api/auth/login", () => HttpResponse.json({ detail: "Too many" }, { status: 429 })));
    const err: ApiError = (await apiFetch<unknown>("/api/auth/login", { method: "POST", body: {} }).catch((e: unknown) => e)) as ApiError;
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(429);
  });

  it("falls back to a generic message when detail is an array", async () => {
    server.use(http.post("/api/x", () => HttpResponse.json({ detail: [{ loc: ["body"] }] }, { status: 422 })));
    const err: ApiError = (await apiFetch<unknown>("/api/x", { method: "POST" }).catch((e: unknown) => e)) as ApiError;
    expect(err.status).toBe(422);
    expect(typeof err.message).toBe("string");
    expect(err.message.length).toBeGreaterThan(0);
  });

  it("JSON-encodes plain-object bodies with Content-Type", async () => {
    let seen: { ct: string | null; body: unknown } | null = null;
    server.use(
      http.post("/api/auth/login", async ({ request }) => {
        seen = { ct: request.headers.get("content-type"), body: await request.json() };
        return HttpResponse.json({ ok: true });
      }),
    );
    await apiFetch<unknown>("/api/auth/login", { method: "POST", body: { email: "a@b.c", password: "pw" } });
    expect(seen).toEqual({ ct: "application/json", body: { email: "a@b.c", password: "pw" } });
  });
});
