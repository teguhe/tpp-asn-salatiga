/** Tipe domain Pengajuan TPP (selaras `app/schemas/pengajuan.py`). */

export type JenisPengajuan = 'INDUK' | 'SUSULAN' | 'REVISI';

export interface PengajuanMasterRow {
  id: number;
  periode: string;
  unit_id: string;
  batch_no: number;
  jenis_pengajuan: JenisPengajuan;
  tanggal_pengajuan: string | null;
  keterangan: string | null;
  status_lock: boolean;
  created_at: string;
  jumlah_detail: number;
  total_bruto: string;
  total_pph21: string;
  total_bpjs: string;
  total_diterima: string;
}

export interface PengajuanDetailRow {
  id: number;
  nip: string;
  nama: string | null;
  jenis_asn: string | null;
  tl1: number;
  tl2: number;
  tl3: number;
  tl4: number;
  psw1: number;
  psw2: number;
  psw3: number;
  psw4: number;
  tmk: number;
  hari_kerja: number;
  hari_hadir: number;
  persentase_kehadiran: string | null;
  potongan_kehadiran_dk_pct: string;
  jasa_pelayanan: string;
  zakat: string;
  tpp_bruto_awal: string;
  prk_persen: string;
  dk_persen: string;
  tpp_diperhitungkan: string;
  pph21_tpp: string;
  pph21_final_jaspel: string;
  pph21_kelebihan_bayar: string;
  bpjs_ppu_1pct: string;
  bpjs_apbd_4pct: string;
  tpp_diterima: string;
  calculated_at: string | null;
}

export interface PengajuanDetailPage {
  master: PengajuanMasterRow;
  items: PengajuanDetailRow[];
  page: number;
  page_size: number;
  total: number;
}

export interface GeneratePengajuanPayload {
  periode: string;
  unit_id: string;
  jenis_pengajuan: JenisPengajuan;
  keterangan?: string | null;
}

export interface GeneratePengajuanResponse {
  id: number;
  periode: string;
  unit_id: string;
  batch_no: number;
  jenis_pengajuan: JenisPengajuan;
  jumlah_detail: number;
  jumlah_dikecualikan: number;
  message: string;
}

/** Input satu baris detail (draft inline edit). */
export interface DetailInputDraft {
  tl1: number;
  tl2: number;
  tl3: number;
  tl4: number;
  psw1: number;
  psw2: number;
  psw3: number;
  psw4: number;
  tmk: number;
  hari_kerja: number;
  hari_hadir: number;
  persentase_kehadiran: number | null;
  jasa_pelayanan: number;
  zakat: number;
}

export interface DetailBulkUpdatePayload {
  items: Array<DetailInputDraft & { id: number }>;
}

export interface DetailBulkUpdateResponse {
  updated: number;
  total: number;
}

export interface CalculatePengajuanResponse {
  id: number;
  processed: number;
  total_bruto: string;
  total_pph21: string;
  total_bpjs_ppu: string;
  total_bpjs_apbd: string;
  total_diterima: string;
  calculated_at: string;
  prior_period_warnings: string[];
}

export type LampiranCode = 'B1' | 'B2' | 'B3' | 'B4' | 'B5' | 'B6';
