export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

/** Like RequestInit, but `body` may be a plain object/array (JSON-encoded automatically). */
export type ApiInit = Omit<RequestInit, "body"> & { body?: unknown };

function isRawBody(b: unknown): b is BodyInit {
  return (
    typeof b === "string" ||
    b instanceof FormData ||
    b instanceof URLSearchParams ||
    b instanceof Blob ||
    b instanceof ArrayBuffer
  );
}

export async function apiFetch<T>(path: string, init: ApiInit = {}): Promise<T> {
  const { body, headers, ...rest } = init;
  const h = new Headers(headers);
  let payload: BodyInit | undefined;
  if (body !== undefined && body !== null) {
    if (isRawBody(body)) {
      payload = body;
    } else {
      payload = JSON.stringify(body);
      if (!h.has("Content-Type")) h.set("Content-Type", "application/json");
    }
  }
  const res = await fetch(path, { ...rest, headers: h, body: payload, credentials: "include" });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data && typeof data.detail === "string") message = data.detail;
    } catch {
      /* non-JSON error body: keep generic message */
    }
    throw new ApiError(res.status, message);
  }
  if (res.status === 204) return null as T;
  return (await res.json()) as T;
}
