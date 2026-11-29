const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "";
const REQUEST_TIMEOUT_MS = 30_000;

export async function api<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      signal: options.signal ?? controller.signal,
      headers: {
        ...(options.body ? { "Content-Type": "application/json" } : {}),
        ...options.headers,
      },
    });

    if (!response.ok) {
      let message = `Request failed (${response.status})`;

      try {
        const payload = await response.json();
        message = typeof payload.detail === "string" ? payload.detail : message;
      } catch {
        // Keep the HTTP error as the fallback.
      }

      throw new Error(message);
    }

    return await response.json() as T;
  } catch (err) {
    if (err instanceof Error && err.name === "AbortError") {
      throw new Error("Request timed out. Please try again.");
    }

    if (err instanceof TypeError) {
      throw new Error("Network error. Please check your connection and try again.");
    }

    throw err;
  } finally {
    clearTimeout(timeout);
  }
}

export function post<T>(path: string, body?: unknown): Promise<T> {
  return api<T>(path, {
    method: "POST",
    ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
  });
}

export function get<T>(path: string): Promise<T> {
  return api<T>(path);
}

export function patch<T>(path: string, body: unknown): Promise<T> {
  return api<T>(path, {
    method: "PATCH",
    body: JSON.stringify(body),
  });
}
