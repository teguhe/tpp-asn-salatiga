/**
 * Klien HTTP terpusat untuk REST API e-TPP ASN.
 *
 * Catatan: seluruh nominal Rupiah dipertahankan sebagai string di
 * lapisan API (Pydantic `Decimal`) agar presisi tidak hilang; frontend
 * hanya memformat tampilan (lihat `agents.md` §1.2).
 */

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/+$/, '');

const TOKEN_STORAGE_KEY = 'access_token';

export interface ApiErrorPayload {
  detail?: string;
  code?: string;
  details?: unknown;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details?: unknown;

  constructor(message: string, status: number, code = 'http_error', details?: unknown) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

function getAccessToken(): string | null {
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setAccessToken(token: string | null): void {
  try {
    if (token) {
      window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    /* localStorage tidak tersedia — abaikan. */
  }
}

export function buildQueryString(params: Record<string, string | number | boolean | null | undefined>): string {
  const searchParams = new URLSearchParams();

  for (const [key, value] of Object.entries(params)) {
    if (value === null || value === undefined || value === '') {
      continue;
    }

    searchParams.set(key, String(value));
  }

  const query = searchParams.toString();

  return query ? `?${query}` : '';
}

export async function apiRequest<TResponse>(
  path: string,
  options: RequestInit = {},
): Promise<TResponse> {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  const headers = new Headers(options.headers);

  headers.set('Accept', 'application/json');

  if (options.body !== undefined && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const token = getAccessToken();

  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  let response: Response;

  try {
    response = await fetch(`${API_BASE_URL}${normalizedPath}`, {
      ...options,
      headers,
    });
  } catch (error) {
    throw new ApiError(
      'Tidak dapat menghubungi server. Periksa koneksi jaringan Anda.',
      0,
      'network_error',
      error,
    );
  }

  if (response.status === 204) {
    return undefined as TResponse;
  }

  const rawText = await response.text();
  let payload: unknown = null;

  if (rawText) {
    try {
      payload = JSON.parse(rawText);
    } catch {
      payload = null;
    }
  }

  if (!response.ok) {
    const errorPayload = (payload ?? {}) as ApiErrorPayload;
    const message =
      typeof errorPayload.detail === 'string'
        ? errorPayload.detail
        : `Permintaan gagal (HTTP ${response.status}).`;

    throw new ApiError(message, response.status, errorPayload.code ?? 'http_error', errorPayload.details);
  }

  return payload as TResponse;
}

export const api = {
  get: <T>(path: string): Promise<T> => apiRequest<T>(path, { method: 'GET' }),
  post: <T>(path: string, body: unknown): Promise<T> =>
    apiRequest<T>(path, { method: 'POST', body: JSON.stringify(body) }),
  put: <T>(path: string, body: unknown): Promise<T> =>
    apiRequest<T>(path, { method: 'PUT', body: JSON.stringify(body) }),
  patch: <T>(path: string, body: unknown): Promise<T> =>
    apiRequest<T>(path, { method: 'PATCH', body: JSON.stringify(body) }),
  delete: <T>(path: string): Promise<T> => apiRequest<T>(path, { method: 'DELETE' }),
};

/** Unggah berkas multipart (mis. import `.xlsx`) ke REST API. */
export async function uploadFile<TResponse>(
  path: string,
  file: File,
  fieldName = 'file',
): Promise<TResponse> {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`;
  const body = new FormData();
  body.append(fieldName, file);

  const headers = new Headers();
  headers.set('Accept', 'application/json');

  const token = getAccessToken();

  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }

  let response: Response;

  try {
    response = await fetch(`${API_BASE_URL}${normalizedPath}`, {
      method: 'POST',
      body,
      headers,
    });
  } catch (error) {
    throw new ApiError(
      'Tidak dapat menghubungi server. Periksa koneksi jaringan Anda.',
      0,
      'network_error',
      error,
    );
  }

  const rawText = await response.text();
  let payload: unknown = null;

  if (rawText) {
    try {
      payload = JSON.parse(rawText);
    } catch {
      payload = null;
    }
  }

  if (!response.ok) {
    const errorPayload = (payload ?? {}) as ApiErrorPayload;
    const message =
      typeof errorPayload.detail === 'string'
        ? errorPayload.detail
        : `Impor gagal (HTTP ${response.status}).`;

    throw new ApiError(message, response.status, errorPayload.code ?? 'http_error', errorPayload.details);
  }

  return payload as TResponse;
}
