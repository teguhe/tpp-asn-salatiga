/** Util murni Pengajuan TPP: draft inline edit & payload. */

import type { DetailInputDraft, PengajuanDetailRow } from '@/types/pengajuan';

export const DETAIL_FIELDS: readonly (keyof DetailInputDraft)[] = [
  'tl1',
  'tl2',
  'tl3',
  'tl4',
  'psw1',
  'psw2',
  'psw3',
  'psw4',
  'tmk',
  'hari_kerja',
  'hari_hadir',
  'persentase_kehadiran',
  'jasa_pelayanan',
  'zakat',
] as const;

/** Ambil angka aman dari string Decimal API. */
export function toNumber(value: string | number | null | undefined): number {
  if (value === null || value === undefined || value === '') {
    return 0;
  }

  const numeric = typeof value === 'number' ? value : Number(value);

  return Number.isFinite(numeric) ? numeric : 0;
}

/** Bangun draft editable dari satu baris detail. */
export function draftFromDetail(detail: PengajuanDetailRow): DetailInputDraft {
  return {
    tl1: detail.tl1,
    tl2: detail.tl2,
    tl3: detail.tl3,
    tl4: detail.tl4,
    psw1: detail.psw1,
    psw2: detail.psw2,
    psw3: detail.psw3,
    psw4: detail.psw4,
    tmk: detail.tmk,
    hari_kerja: detail.hari_kerja,
    hari_hadir: detail.hari_hadir,
    persentase_kehadiran:
      detail.persentase_kehadiran === null ? null : toNumber(detail.persentase_kehadiran),
    jasa_pelayanan: toNumber(detail.jasa_pelayanan),
    zakat: toNumber(detail.zakat),
  };
}

/** Bandingkan draft dengan nilai asli (deteksi perubahan). */
export function draftChanged(detail: PengajuanDetailRow, draft: DetailInputDraft): boolean {
  const original = draftFromDetail(detail);

  return DETAIL_FIELDS.some((field) => original[field] !== draft[field]);
}

/** Payload bulk: hanya baris yang berubah. */
export function buildDetailPayload(
  details: PengajuanDetailRow[],
  drafts: Map<number, DetailInputDraft>,
): Array<DetailInputDraft & { id: number }> {
  return details
    .filter((detail) => {
      const draft = drafts.get(detail.id);

      return draft !== undefined && draftChanged(detail, draft);
    })
    .map((detail) => ({ id: detail.id, ...(drafts.get(detail.id) as DetailInputDraft) }));
}

/** Total baris (TPP diperhitungkan) dari daftar detail. */
export function sumDetail(details: PengajuanDetailRow[], field: 'tpp_diperhitungkan' | 'pph21_tpp' | 'tpp_diterima'): number {
  return details.reduce((total, detail) => total + toNumber(detail[field]), 0);
}
