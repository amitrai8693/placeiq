const DEFAULT_API_BASE =
  typeof window !== 'undefined' && !['localhost', '127.0.0.1'].includes(window.location.hostname)
    ? '/api/v1'
    : 'http://localhost:8000/api/v1';

const API_BASE = import.meta.env.VITE_API_URL || DEFAULT_API_BASE;

export interface ApiErrorShape {
  code: string;
  message: string;
  details?: unknown;
}

export class ApiError extends Error {
  status: number;
  code: string;
  details?: unknown;

  constructor(status: number, body: ApiErrorShape) {
    super(body.message || 'API request failed');
    this.status = status;
    this.code = body.code || 'API_ERROR';
    this.details = body.details;
  }
}

async function refreshAccessToken(): Promise<string | null> {
  try {
    const res = await fetch(`${API_BASE}/auth/refresh`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json' },
    });
    if (!res.ok) return null;
    const data = await res.json();
    localStorage.setItem('placeiq_access_token', data.access_token);
    if (data.user) {
      localStorage.setItem('placeiq_user', JSON.stringify(data.user));
    }
    return data.access_token;
  } catch {
    return null;
  }
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  retryOnAuth = true
): Promise<T> {
  const token = localStorage.getItem('placeiq_access_token');
  const headers = new Headers(options.headers || {});
  if (!(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  const isPublicAuthRoute =
    path.startsWith('/auth/login') ||
    path.startsWith('/auth/register') ||
    path.startsWith('/auth/student/register') ||
    path.startsWith('/auth/accept-invite') ||
    path.startsWith('/auth/forgot-password') ||
    path.startsWith('/auth/reset-password') ||
    path.startsWith('/auth/resend-otp');
  if (token && !isPublicAuthRoute) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...options,
      credentials: 'include',
      headers,
    });
  } catch {
    const isRemoteHost =
      typeof window !== 'undefined' &&
      !['localhost', '127.0.0.1'].includes(window.location.hostname);
    const isLocalApi = API_BASE.includes('localhost') || API_BASE.includes('127.0.0.1');
    const message =
      isRemoteHost && isLocalApi
        ? `No production backend URL is configured (VITE_API_URL defaults to ${API_BASE}). Configure VITE_API_URL in Vercel or run against http://localhost:5173.`
        : `Cannot reach PlaceIQ API (${API_BASE}). Make sure the backend server is running and CORS allows this origin.`;
    throw new ApiError(0, {
      code: 'NETWORK_ERROR',
      message,
    });
  }

  if (res.status === 401 && retryOnAuth && !isPublicAuthRoute) {
    const newToken = await refreshAccessToken();
    if (newToken) {
      headers.set('Authorization', `Bearer ${newToken}`);
      res = await fetch(`${API_BASE}${path}`, {
        ...options,
        credentials: 'include',
        headers,
      });
    }
  }

  if (!res.ok) {
    let errBody: ApiErrorShape = { code: `HTTP_${res.status}`, message: res.statusText };
    try {
      const parsed = await res.json();
      if (parsed.code && parsed.message) {
        const detailMsg =
          Array.isArray(parsed.details) && parsed.details[0]?.msg ? `: ${parsed.details[0].msg}` : '';
        errBody = { ...parsed, message: `${parsed.message}${detailMsg}`, details: parsed.details };
      } else if (parsed.detail) {
        errBody =
          typeof parsed.detail === 'string'
            ? { code: `HTTP_${res.status}`, message: parsed.detail }
            : parsed.detail;
      }
    } catch {
      // non-json error
    }
    throw new ApiError(res.status, errBody);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export function getApiBase(): string {
  return API_BASE;
}
