export const API = "/api/v1";

let accessToken = sessionStorage.getItem("nexacx_access_token") ?? "";
let refreshToken = sessionStorage.getItem("nexacx_refresh_token") ?? "";
let refreshTimer: number | undefined;
let refreshInFlight: Promise<void> | undefined;

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

function setTokens(access: string, refresh?: string) {
  accessToken = access;
  refreshToken = refresh ?? refreshToken;
  sessionStorage.setItem("nexacx_access_token", accessToken);
  if (refreshToken) sessionStorage.setItem("nexacx_refresh_token", refreshToken);
  window.clearTimeout(refreshTimer);
  try {
    const part = access.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    const padded = part.padEnd(Math.ceil(part.length / 4) * 4, "=");
    const payload = JSON.parse(atob(padded));
    refreshTimer = window.setTimeout(
      () => void refreshAccessToken().catch(() => undefined),
      Math.max(1000, payload.exp * 1000 - Date.now() - 60_000),
    );
  } catch {
    // The API request fallback still refreshes the token if the expiry cannot be decoded.
  }
}

export function clearSession() {
  accessToken = "";
  refreshToken = "";
  window.clearTimeout(refreshTimer);
  sessionStorage.removeItem("nexacx_access_token");
  sessionStorage.removeItem("nexacx_refresh_token");
  window.dispatchEvent(new Event("nexacx:session-expired"));
}

export async function signIn(email: string, password: string) {
  const result = await request<{ access_token: string; refresh_token: string }>(
    "/auth/login",
    { method: "POST", body: { email, password } },
    false,
  );
  setTokens(result.access_token, result.refresh_token);
}

export async function register(payload: { email: string; password: string; tenant_name: string }) {
  return request<{ message: string }>("/auth/register", { method: "POST", body: payload }, false);
}

async function refreshAccessToken() {
  if (refreshInFlight) return refreshInFlight;
  if (!refreshToken) throw new ApiError("Your session has expired. Please sign in again.", 401);
  refreshInFlight = (async () => {
    try {
      const result = await request<{ access_token: string; refresh_token: string }>(
        "/auth/refresh",
        { method: "POST", body: { refresh_token: refreshToken } },
        false,
      );
      setTokens(result.access_token, result.refresh_token);
    } catch (error) {
      clearSession();
      throw error;
    } finally {
      refreshInFlight = undefined;
    }
  })();
  return refreshInFlight;
}

type RequestOptions = {
  method?: string;
  body?: unknown;
  headers?: Record<string, string>;
};

async function request<T>(path: string, options: RequestOptions = {}, retry = true): Promise<T> {
  const headers = new Headers(options.headers);
  if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
  if (options.body !== undefined && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(`${API}${path}`, {
    method: options.method ?? "GET",
    headers,
    body:
      options.body === undefined
        ? undefined
        : options.body instanceof FormData
          ? options.body
          : JSON.stringify(options.body),
  });
  if (
    response.status === 401 &&
    retry &&
    !["/auth/login", "/auth/register", "/auth/refresh"].includes(path)
  ) {
    if (!refreshToken) {
      clearSession();
      throw new ApiError("Your session has expired. Please sign in again.", 401);
    }
    await refreshAccessToken();
    return request<T>(path, options, false);
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(data?.detail ?? data?.message ?? `Request failed (${response.status})`, response.status);
  }
  return data as T;
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body: unknown, headers?: Record<string, string>) =>
    request<T>(path, { method: "POST", body, headers }),
  patch: <T>(path: string, body: unknown) => request<T>(path, { method: "PATCH", body }),
  delete: <T>(path: string, body?: unknown) => request<T>(path, { method: "DELETE", body }),
  upload: <T>(path: string, body: FormData) => request<T>(path, { method: "POST", body }),
};

export type UserProfile = { email: string; tenant_name: string; tenant_id: string; widget_key: string };
