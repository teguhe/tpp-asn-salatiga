/** Tipe domain Penetapan Pencairan TPP (selaras `app/schemas/pencairan.py`). */

export type JenisPengajuanCode = 'INDUK' | 'SUSULAN' | 'REVISI';
export type StatusPencairan = 'APPROVED' | 'REVOKED';

export interface PencairanHistoryOption {
  id_pengajuan: number;
  periode: string;
  unit_id: string;
  batch_no: number;
  jenis_pengajuan: JenisPengajuanCode;
  jumlah_pegawai: number;
  sudah_ditetapkan: number;
  belum_ditetapkan: number;
  total_bruto: string;
  calculated_at: string | null;
  label: string;
}

export interface PencairanItem {
  id: number;
  id_pengajuan_detail: number;
  periode: string;
  unit_id: string;
  nip: string;
  nama: string;
  jenis_asn: string;
  nomor_rekening: string | null;
  npwp: string | null;
  tpp_bruto: string;
  tpp_beban_kerja: string;
  tpp_prestasi_kerja: string;
  tpp_kondisi_kerja: string;
  tpp_kelangkaan_profesi: string;
  jasa_pelayanan: string;
  pph21_tpp: string;
  pph21_final_jaspel: string;
  bpjs_ppu_1pct: string;
  bpjs_apbd_4pct: string;
  tpp_diterima: string;
  is_active_approved: boolean;
}

export interface PencairanApproval {
  id: number;
  periode: string;
  unit_id: string;
  id_pengajuan: number;
  nomor_penetapan: string;
  total_pegawai: number;
  total_bruto: string;
  total_pph21: string;
  total_bpjs_ppu: string;
  total_bpjs_apbd: string;
  total_diterima: string;
  statement_accepted: boolean;
  status: StatusPencairan;
  approved_by: number;
  approved_at: string;
  revoked_by: number | null;
  revoked_at: string | null;
  revoke_reason: string | null;
}

export interface PencairanApprovalDetail extends PencairanApproval {
  items: PencairanItem[];
}

export interface ApprovePayload {
  id_pengajuan: number;
  detail_ids: number[];
  statement_accepted: true;
  nomor_penetapan?: string | null;
}

export interface ApproveResponse {
  approval: PencairanApprovalDetail;
  message: string;
}
