/** Helper autentikasi: penyimpanan token & pemetaan DTO pengguna. */

import type { AuthUser, BackendUser, UserRole } from '@/types/auth';

export const TOKEN_STORAGE_KEY = 'access_token';

/** Baca access token JWT dari localStorage (null bila tidak tersedia). */
export function getStoredToken(): string | null {
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

/** Simpan/hapus access token JWT. */
export function storeToken(token: string | null): void {
  try {
    if (token) {
      window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    /* storage tidak tersedia (mode privat) — abaikan. */
  }
}

/** Petakan DTO `/auth/me` menjadi model UI. */
export function mapBackendUser(user: BackendUser): AuthUser {
  return {
    id: user.id,
    uid: String(user.id),
    email: user.email,
    fullName: user.full_name,
    photoUrl: user.photo_url,
    role: user.role,
    unitId: user.unit_id,
    unitName: user.unit_id,
    isActive: user.is_active,
  };
}

/** Daftar peran yang valid (untuk dropdown). */
export const USER_ROLES: UserRole[] = [
  'super_admin',
  'admin_utama',
  'admin_kota',
  'admin_opd',
  'audit',
];
