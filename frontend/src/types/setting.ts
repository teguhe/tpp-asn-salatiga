/** Tipe domain Setting, Pengguna, API Key, dan Backup. */

export type UserRole = 'super_admin' | 'admin_utama' | 'admin_kota' | 'admin_opd' | 'audit';

export interface UserRow {
  id: number;
  email: string;
  full_name: string;
  photo_url: string | null;
  role: UserRole;
  unit_id: string | null;
  custom_permissions: string[] | null;
  is_active: boolean;
  last_login_at: string | null;
  created_at: string | null;
}

export interface UserUpdatePayload {
  full_name?: string;
  role?: UserRole;
  unit_id?: string | null;
  custom_permissions?: string[] | null;
  is_active?: boolean;
}

export interface MaxPeriodStatus {
  max_period: string;
}

export interface MaintenanceStatus {
  maintenance_mode: boolean;
  updated_at: string | null;
}

export interface TelegramConfig {
  enabled: boolean;
  chat_id: string | null;
  bot_token_masked: string | null;
  has_token: boolean;
  updated_at: string | null;
}

export interface TelegramUpdatePayload {
  enabled: boolean;
  chat_id?: string | null;
  bot_token?: string | null;
}

export interface CalculationParameterRow {
  id: number;
  periode: string;
  tl1: string;
  tl2: string;
  tl3: string;
  tl4: string;
  psw1: string;
  psw2: string;
  psw3: string;
  psw4: string;
  tmk: string;
  hukdis_ringan: string;
  hukdis_sedang: string;
  hukdis_berat: string;
  cuti_sakit_pct: string;
  nrb_pct: string;
  is_nrb_active: boolean;
  tanggal_aktif_asn: string;
  bpjs_max_cap: string;
  attendance_below_50_enabled: boolean;
  attendance_below_50_tiers: Array<Record<string, unknown>> | null;
  thr_13_policy_pct: string;
  is_pph_dtp: boolean;
  is_bpjs_exempt: boolean;
  updated_at: string | null;
}

export type CalculationParameterUpdate = Partial<
  Omit<CalculationParameterRow, 'id' | 'periode' | 'updated_at'>
>;

export interface ApiKeyRow {
  id: number;
  owner_email: string;
  label: string;
  key_prefix: string;
  scopes: string[] | null;
  expires_at: string;
  is_active: boolean;
  created_at: string | null;
}

export interface ApiKeyCreated extends ApiKeyRow {
  raw_key: string;
}

export interface ApiKeyCreatePayload {
  owner_email: string;
  label: string;
  scopes: string[];
  expires_at: string;
}

export interface ApiAccessLogRow {
  id: number;
  api_key_id: number | null;
  owner_email: string | null;
  method: string | null;
  endpoint: string | null;
  query_params: string | null;
  status_code: number | null;
  ip_address: string | null;
  duration_ms: number | null;
  created_at: string;
}

export interface BackupLogRow {
  id: number;
  filename: string;
  file_size_bytes: number | null;
  encryption_algo: string | null;
  action_type: 'BACKUP' | 'RESTORE' | null;
  status: string;
  created_at: string;
}

export interface BackupCreated {
  filename: string;
  size_bytes: number;
  encryption_algo: string;
  checksum_sha256: string;
  created_at: string;
}

export type SettingTab =
  | 'umum'
  | 'telegram'
  | 'parameter'
  | 'pengguna'
  | 'api-key'
  | 'backup';
