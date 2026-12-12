/** Tipe domain Monitoring, Log Aktivitas, dan Export. */

export interface MonitoringTppRow {
  unit_id: string;
  nama_unit: string | null;
  jumlah_asn: number;
  tpp_bruto: string;
  tpp_diperhitungkan: string;
  tpp_diterima: string;
}

export interface MonitoringPph21Row {
  unit_id: string;
  nama_unit: string | null;
  jumlah_asn: number;
  pph21_tpp: string;
  pph21_final_jaspel: string;
  pph21_kelebihan_bayar: string;
  total_pph21: string;
}

export interface MonitoringBpjsRow {
  unit_id: string;
  nama_unit: string | null;
  jumlah_asn: number;
  bpjs_ppu_1pct: string;
  bpjs_apbd_4pct: string;
  total_bpjs: string;
}

export interface ActivityLogRow {
  id: number;
  user_id: number | null;
  user_email: string | null;
  role: string | null;
  action: string;
  module: string;
  target_id: string | null;
  details: unknown;
  ip_address: string | null;
  created_at: string;
}

export type MonitoringTab = 'tpp' | 'pph21' | 'bpjs';

export interface ExportDefinition {
  key: string;
  titleKey: string;
  descriptionKey: string;
  filename: string;
  path: (periode: string, unitId: string) => string;
  requiresUnit?: boolean;
}
