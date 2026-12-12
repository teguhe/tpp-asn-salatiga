/** Unduh berkas dari REST API (PDF/Excel) dengan header Authorization. */

import { ApiError } from '@/lib/api';

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/+$/, '');
const TOKEN_STORAGE_KEY = 'access_token';

/** Ambil nama file dari header `Content-Disposition`. */
export function filenameFromDisposition(header: string | null, fallback: string): string {
  if (!header) {
    return fallback;
  }

  const match = /filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(header);

  return match ? decodeURIComponent(match[1]) : fallback;
}

/** Unduh berkas biner (PDF/XLSX) lalu picu penyimpanan browser. */
export async function downloadFile(path: string, fallbackFilename: string): Promise<void> {
  const token = (() => {
    try {
      return window.localStorage.getItem(TOKEN_STORAGE_KEY);
    } catch {
      return null;
    }
  })();

  const headers: Record<string, string> = {};

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}${path}`, { headers });

  if (!response.ok) {
    let message = `Unduhan gagal (HTTP ${response.status}).`;

    try {
      const payload = (await response.json()) as { detail?: string };
      message = payload.detail ?? message;
    } catch {
      /* bukan JSON — abaikan. */
    }

    throw new ApiError(message, response.status, 'download_error');
  }

  const blob = await response.blob();
  const filename = filenameFromDisposition(
    response.headers.get('Content-Disposition'),
    fallbackFilename,
  );
  const url = window.URL.createObjectURL(blob);
  const anchor = document.createElement('a');

  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.URL.revokeObjectURL(url);
}
