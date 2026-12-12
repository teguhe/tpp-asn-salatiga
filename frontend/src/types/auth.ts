/**
 * Tipe domain autentikasi & RBAC.
 * Matriks peran lengkap: `prd.md` §3.
 */

export type UserRole =
  | 'super_admin'
  | 'admin_utama'
  | 'admin_kota'
  | 'admin_opd'
  | 'audit';

export interface AuthUser {
  id: number | null;
  uid: string;
  email: string;
  fullName: string;
  photoUrl: string | null;
  role: UserRole;
  unitId: string | number | null;
  unitName: string | null;
  isActive: boolean;
}

export interface AuthError {
  code: 'firebase_missing' | 'login_failed' | 'pending_activation' | 'network' | 'inactive';
  message: string;
}

/** DTO pengguna dari backend `/auth/me` & `TokenResponse.user`. */
export interface BackendUser {
  id: number;
  email: string;
  full_name: string;
  photo_url: string | null;
  role: UserRole;
  unit_id: string | null;
  is_active: boolean;
}

export interface GoogleLoginResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: BackendUser;
}
