const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1"
).replace(/\/$/, "");

export function apiUrl(path: string) {
  return `${API_BASE_URL}${path}`;
}

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly code?: string,
    public readonly requestId?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export async function apiRequest<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers,
    credentials: "include",
  });

  if (!response.ok) {
    let message = "Something went wrong. Please try again.";
    let code: string | undefined;
    let requestId: string | undefined;
    try {
      const body = (await response.json()) as {
        detail?: string;
        error?: { code?: string; message?: string };
        request_id?: string;
      };
      if (body.error?.message) message = body.error.message;
      else if (body.detail) message = body.detail;
      code = body.error?.code;
      requestId = body.request_id;
    } catch {
      // Keep the friendly fallback when the API did not return JSON.
    }
    throw new ApiError(message, response.status, code, requestId);
  }

  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}
