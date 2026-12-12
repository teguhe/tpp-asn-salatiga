/**
 * Tipe domain Master Besaran TPP bulanan.
 *
 * Seluruh nominal dikirim/diterima sebagai **string** (Decimal backend)
 * untuk menjaga presisi; konversi ke number hanya untuk tampilan.
 *
 * Istilah identitas mengikuti data sumber (e-SIMPEG/SIPD):
 * - `induk_id`   : kode OPD/induk unit.
 * - `unit_id`    : kode unit kerja/posisi.
 * - `jabatan_id` : kode jabatan; STRUKTURAL → sama dengan `unit_id`.
 */

export type JenisJabatan = 'STRUKTURAL' | 'FUNGSIONAL' | 'PELAKSANA';

export const JENIS_JABATAN_TABS: readonly JenisJabatan[] = [
  'STRUKTURAL',
  'FUNGSIONAL',
  'PELAKSANA',
] as const;

/** Delapan komponen nominal (4 reguler + 4 tambahan). */
export const NOMINAL_FIELDS = [
  'beban_kerja',
  'prestasi_kerja',
  'kondisi_kerja',
  'kelangkaan_profesi',
  'tambahan_beban_kerja',
  'tambahan_prestasi_kerja',
  'tambahan_kondisi_kerja',
  'tambahan_kelangkaan_profesi',
] as const;

export type NominalField = (typeof NOMINAL_FIELDS)[number];

export interface TppBesaran {
  id: number;
  periode: string;
  induk_id: string;
  unit_id: string;
  jabatan_id: string;
  jenis_jabatan: JenisJabatan;
  nama_unit: string | null;
  nama_jabatan: string | null;
  beban_kerja: string;
  prestasi_kerja: string;
  kondisi_kerja: string;
  kelangkaan_profesi: string;
  tambahan_beban_kerja: string;
  tambahan_prestasi_kerja: string;
  tambahan_kondisi_kerja: string;
  tambahan_kelangkaan_profesi: string;
  total_reguler: string;
  total_tambahan: string;
  total_besaran: string;
  created_by: number | null;
  updated_by: number | null;
  created_at: string;
  updated_at: string;
}

export interface PaginationMeta {
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
  has_next: boolean;
  has_prev: boolean;
}

export interface PaginatedResponse<T> {
  items: T[];
  meta: PaginationMeta;
}

export interface TppBesaranSummaryRow {
  jenis_jabatan: JenisJabatan;
  jumlah: number;
  total_beban_kerja: string;
  total_prestasi_kerja: string;
  total_kondisi_kerja: string;
  total_kelangkaan_profesi: string;
  total_tambahan_beban_kerja: string;
  total_tambahan_prestasi_kerja: string;
  total_tambahan_kondisi_kerja: string;
  total_tambahan_kelangkaan_profesi: string;
  grand_total: string;
}

/** Payload create/update (nilai nominal berupa string desimal). */
export interface TppBesaranPayload {
  periode: string;
  induk_id: string;
  unit_id: string;
  jabatan_id: string;
  jenis_jabatan: JenisJabatan;
  nama_unit: string | null;
  nama_jabatan: string | null;
  beban_kerja: string;
  prestasi_kerja: string;
  kondisi_kerja: string;
  kelangkaan_profesi: string;
  tambahan_beban_kerja: string;
  tambahan_prestasi_kerja: string;
  tambahan_kondisi_kerja: string;
  tambahan_kelangkaan_profesi: string;
}

export interface TppBesaranBulkItem extends TppBesaranPayload {
  id: number;
}

export interface TppBesaranBulkRequest {
  items: TppBesaranBulkItem[];
}

export interface TppBesaranBulkResponse {
  created: number;
  updated: number;
  items: TppBesaran[];
}

/** Satu unit kerja pada master hierarki induk OPD → unit posisi. */
export interface MasterUnit {
  unit_id: string;
  induk_id: string | null;
  nama_unit: string;
}

export interface MasterUnitListResponse {
  items: MasterUnit[];
  total: number;
}

/** Draf perubahan nominal per id baris. */
export type TppBesaranDraft = Record<NominalField, number>;

/** Nilai 8 komponen nominal pada form (number untuk input uang). */
export type NominalState = Record<NominalField, number>;

/** Nilai total per komponen (untuk footer ringkasan). */
export type NominalTotals = Record<NominalField, number> & { grandTotal: number };
