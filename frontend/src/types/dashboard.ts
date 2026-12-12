/** Tipe domain Dashboard Summary (selaras `app/schemas/dashboard.py`). */

export interface DashboardContext {
  user_email: string;
  user_name: string;
  role: string;
  unit_id: string | null;
  periode: string;
  max_period: string;
  maintenance_mode: boolean;
  ptkp_tahun: number;
  ptkp_locked: boolean;
}

export interface DashboardKpi {
  total_users: number;
  active_users: number;
  users_by_role: Record<string, number>;
  total_periods: number;
  first_period: string | null;
  last_period: string | null;
}

export interface DashboardStats {
  total_tpp_bruto: string;
  total_tpp_diperhitungkan: string;
  total_tpp_netto: string;
  total_pph21: string;
  total_bpjs_ppu: string;
  total_bpjs_apbd: string;
  jumlah_pengajuan: number;
  jumlah_pengajuan_locked: number;
  jumlah_pencairan_approved: number;
  jumlah_asn_dicairkan: number;
}

export interface OpdProgressRow {
  unit_id: string;
  nama_unit: string | null;
  jumlah_pengajuan: number;
  jumlah_locked: number;
  jumlah_asn: number;
  tpp_bruto: string;
  tpp_diterima: string;
  jumlah_cair: number;
  persen_cair: string;
}

export interface DashboardSummaryResponse {
  context: DashboardContext;
  kpi: DashboardKpi;
  stats: DashboardStats;
  per_opd: OpdProgressRow[];
  generated_at: string;
}
