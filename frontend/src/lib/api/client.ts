/** Core API client; shared transport and session state live in client.ts. */


// -------------------------------------------------------------
// Configuration & Environment Helpers
// -------------------------------------------------------------
const DEMO_MODE_STORAGE_KEY = 'bodywise_explicit_demo_mode';

const BASE_URL_STORAGE_KEY = 'api_base_url';

const DEV_USER_STORAGE_KEY = 'active_user_id';

const ACCESS_TOKEN_STORAGE_KEY = 'bodywise_access_token';

const REFRESH_TOKEN_STORAGE_KEY = 'bodywise_refresh_token';

let accessToken: string | null = typeof window !== 'undefined' ? localStorage.getItem(ACCESS_TOKEN_STORAGE_KEY) : null;

let isRefreshing = false;

let refreshPromise: Promise<boolean> | null = null;

export function getRefreshToken(): string | null {
  if (typeof window !== 'undefined') {
    return localStorage.getItem(REFRESH_TOKEN_STORAGE_KEY);
  }
  return null;
}

export function saveTokens(access: string | null, refresh?: string | null): void {
  accessToken = access;
  if (typeof window !== 'undefined') {
    if (access) {
      localStorage.setItem(ACCESS_TOKEN_STORAGE_KEY, access);
    } else {
      localStorage.removeItem(ACCESS_TOKEN_STORAGE_KEY);
    }
    if (refresh !== undefined) {
      if (refresh) {
        localStorage.setItem(REFRESH_TOKEN_STORAGE_KEY, refresh);
      } else {
        localStorage.removeItem(REFRESH_TOKEN_STORAGE_KEY);
      }
    }
  }
}

export class ApiError extends Error {
  status: number;
  data?: unknown;

  constructor(message: string, status: number = 500, data?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.data = data;
    if (status === 401 && !getRefreshToken()) {
      saveTokens(null, null);
      if (typeof window !== 'undefined') window.dispatchEvent(new Event('bodywise-auth-expired'));
    }
  }
}

export function parseOptionalNumeric(val: unknown): number | undefined {
  if (val === null || val === undefined || val === '') return undefined;
  const num = typeof val === 'number' ? val : Number(typeof val === 'string' ? val.trim() : val);
  return Number.isFinite(num) ? num : undefined;
}

export function getApiBaseUrl(): string {
  if (getAuthMode() === 'development' && typeof window !== 'undefined') {
    const saved = localStorage.getItem(BASE_URL_STORAGE_KEY);
    if (saved) return saved.replace(/\/$/, '');
  }
  return (process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000').replace(/\/$/, '');
}

export function setApiBaseUrl(url: string): void {
  if (getAuthMode() === 'development' && typeof window !== 'undefined') {
    localStorage.setItem(BASE_URL_STORAGE_KEY, url.trim().replace(/\/$/, ''));
  }
}

export function getAuthMode(): 'development' | 'production' {
  const mode = process.env.NEXT_PUBLIC_AUTH_MODE || 'production';
  return mode.toLowerCase() === 'development' ? 'development' : 'production';
}

export function hasAccessToken(): boolean {
  return Boolean(accessToken || getRefreshToken());
}

export async function clearAccessToken(): Promise<void> {
  const refresh = getRefreshToken();
  if (refresh) {
    try {
      await fetch(`${getApiBaseUrl()}/auth/logout`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({ refresh_token: refresh }),
      });
    } catch {
      // Best effort logout
    }
  }
  saveTokens(null, null);
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new Event('bodywise-auth-expired'));
  }
}

export async function refreshAccessTokenApi(): Promise<boolean> {
  if (isRefreshing && refreshPromise) {
    return refreshPromise;
  }
  const currentRefresh = getRefreshToken();
  if (!currentRefresh) {
    saveTokens(null, null);
    if (typeof window !== 'undefined') window.dispatchEvent(new Event('bodywise-auth-expired'));
    return false;
  }

  isRefreshing = true;
  refreshPromise = (async () => {
    try {
      const res = await fetch(`${getApiBaseUrl()}/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify({ refresh_token: currentRefresh }),
      });
      if (res.ok) {
        const data = await res.json();
        if (data.access_token && typeof data.access_token === 'string') {
          saveTokens(data.access_token, typeof data.refresh_token === 'string' ? data.refresh_token : currentRefresh);
          return true;
        }
      }
    } catch {
      // Network or host offline
    }
    saveTokens(null, null);
    if (typeof window !== 'undefined') window.dispatchEvent(new Event('bodywise-auth-expired'));
    return false;
  })().finally(() => {
    isRefreshing = false;
    refreshPromise = null;
  });

  return refreshPromise;
}

export async function restoreSession(): Promise<boolean> {
  if (getAuthMode() === 'development') return true;
  if (accessToken) return true;
  if (getRefreshToken()) {
    return await refreshAccessTokenApi();
  }
  return false;
}

export function getActiveUserId(): string {
  if (typeof window !== 'undefined') {
    const saved = localStorage.getItem(DEV_USER_STORAGE_KEY);
    if (saved) return saved.trim();
  }
  return process.env.NEXT_PUBLIC_DEV_USER_ID || 'demo-user';
}

export function setActiveUserId(userId: string): void {
  if (typeof window !== 'undefined') {
    localStorage.setItem(DEV_USER_STORAGE_KEY, userId.trim());
  }
}

/**
 * Chế độ Demo tường minh (Explicit Demo Mode):
 * Mặc định tắt (false). Chỉ kích hoạt khi người dùng chủ động bật công tắc demo để xem mẫu UI.
 */
export function isExplicitDemoMode(): boolean {
  if (getAuthMode() !== 'development') return false;
  if (typeof window !== 'undefined') {
    return localStorage.getItem(DEMO_MODE_STORAGE_KEY) === 'true';
  }
  return false;
}

export function setExplicitDemoMode(enabled: boolean): void {
  if (typeof window !== 'undefined') {
    localStorage.setItem(DEMO_MODE_STORAGE_KEY, enabled ? 'true' : 'false');
  }
}

function getRequestHeaders(extraHeaders: Record<string, string> = {}): Record<string, string> {
  const headers: Record<string, string> = {
    Accept: 'application/json',
    ...extraHeaders,
  };

  // Chỉ gắn X-Dev-User-Id khi ở chế độ development được cấu hình tường minh
  if (getAuthMode() === 'development') {
    headers['X-Dev-User-Id'] = getActiveUserId();
  } else if (accessToken) {
    headers.Authorization = `Bearer ${accessToken}`;
  }
  return headers;
}

export async function fetchWithAuth(url: string, init: RequestInit = {}): Promise<Response> {
  const customHeaders = (init.headers as Record<string, string>) || {};
  let res = await fetch(url, {
    ...init,
    headers: getRequestHeaders(customHeaders),
  });

  if (res.status === 401 && getAuthMode() === 'production' && getRefreshToken()) {
    const refreshed = await refreshAccessTokenApi();
    if (refreshed) {
      res = await fetch(url, {
        ...init,
        headers: getRequestHeaders(customHeaders),
      });
    }
  }

  return res;
}
