/**
 * Tipe domain autentikasi & RBAC.
 * Matriks peran lengkap: `prd.md` §3.
 */

export type UserRole =
  | 'super_admin'
  | 'admin_utama'
  | 'admin_kota'
  | 'admin_opd'
  | 'auditor';

export interface AuthUser {
  uid: string;
  email: string;
  fullName: string;
  photoUrl: string | null;
  role: UserRole;
  unitId: number | null;
  unitName: string | null;
  isActive: boolean;
}
