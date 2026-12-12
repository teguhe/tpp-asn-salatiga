/** Tipe domain Master Data (PTKP, PPh Final, import master bulanan). */

export type StatusKawin = 'TK' | 'K';
export type TerCategory = 'A' | 'B' | 'C';
export type KategoriFinal = 'PLT_PLH_PJ' | 'TUBEL_BEASISWA' | 'PENUGASAN';

export interface PtkpRow {
  id: number;
  tahun: number;
  nip: string;
  nama: string;
  status_kawin: StatusKawin;
  jumlah_tanggungan: number;
  ter_category: TerCategory;
  is_midyear_addition: boolean;
  created_at: string;
}

export interface PtkpLockStatus {
  tahun: number;
  is_locked: boolean;
  statement_accepted: boolean;
  locked_by: number | null;
  locked_at: string | null;
}

export interface PtkpPayload {
  nip: string;
  nama: string;
  status_kawin: StatusKawin;
  jumlah_tanggungan: number;
}

export interface ImportRowError {
  row: number;
  column: string;
  message: string;
}

export interface ImportSummary {
  module?: string;
  label?: string;
  tahun?: number;
  total_rows: number;
  created: number;
  updated: number;
  skipped: number;
  errors: ImportRowError[];
}

export interface SpecialFinalRow {
  id: number;
  periode: string;
  unit_id: string;
  kategori: KategoriFinal;
  nip: string;
  nama: string;
  jabatan_definitif: string | null;
  jabatan_dirangkap: string | null;
  tgl_mulai: string | null;
  tgl_selesai: string | null;
  tpp_bk: string;
  tpp_pk: string;
  tpp_kk: string;
  tpp_kp: string;
  pot_nrb: string;
  tarif_pph_final: string;
  tpp_kriteria: string;
  pph21_final: string;
  tpp_diterima: string;
  nomor_rekening: string | null;
  npwp: string | null;
  created_at: string;
}

export interface SpecialFinalPayload {
  periode: string;
  unit_id: string;
  kategori: KategoriFinal;
  nip: string;
  nama: string;
  jabatan_definitif?: string | null;
  jabatan_dirangkap?: string | null;
  tgl_mulai?: string | null;
  tgl_selesai?: string | null;
  tpp_bk: string;
  tpp_pk: string;
  tpp_kk: string;
  tpp_kp: string;
  pot_nrb: string;
  tarif_pph_final: string;
  nomor_rekening?: string | null;
  npwp?: string | null;
}

export interface SpecialFinalCalculateResult {
  processed: number;
  total_kriteria: string;
  total_pph21_final: string;
  total_diterima: string;
}

export interface MasterImportModule {
  key: string;
  label: string;
  description: string;
  templatePath: string;
  importPath: string;
}
