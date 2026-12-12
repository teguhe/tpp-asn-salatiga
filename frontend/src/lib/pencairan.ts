/** Util murni Penetapan Pencairan TPP. */

import { toNumber } from '@/lib/pengajuan';
import type { PengajuanDetailRow } from '@/types/pengajuan';

export interface SelectionSummary {
  count: number;
  total: number;
  bruto: number;
  pph21: number;
  bpjs: number;
  diterima: number;
}

/** Set NIP yang sudah ditetapkan cair (tidak eligible). */
export function approvedNipSet(nips: readonly string[]): Set<string> {
  return new Set(nips.map((nip) => nip.trim()));
}

/** True bila baris sudah ditetapkan cair. */
export function isRowApproved(
  detail: PengajuanDetailRow,
  approvedNips: Set<string>,
): boolean {
  return approvedNips.has(detail.nip);
}

/** Baris yang masih eligible untuk ditetapkan. */
export function eligibleRows(
  details: readonly PengajuanDetailRow[],
  approvedNips: Set<string>,
): PengajuanDetailRow[] {
  return details.filter((detail) => !isRowApproved(detail, approvedNips));
}

/** Agregat baris terpilih (hanya untuk tampilan ringkasan). */
export function summarizeSelection(rows: readonly PengajuanDetailRow[]): SelectionSummary {
  return rows.reduce<SelectionSummary>(
    (accumulator, row) => ({
      count: accumulator.count + 1,
      total: accumulator.total + 1,
      bruto: accumulator.bruto + toNumber(row.tpp_diperhitungkan),
      pph21: accumulator.pph21 + toNumber(row.pph21_tpp),
      bpjs:
        accumulator.bpjs + toNumber(row.bpjs_ppu_1pct) + toNumber(row.bpjs_apbd_4pct),
      diterima: accumulator.diterima + toNumber(row.tpp_diterima),
    }),
    { count: 0, total: 0, bruto: 0, pph21: 0, bpjs: 0, diterima: 0 },
  );
}

/** Payload approve dari id detail terpilih. */
export function buildApprovePayload(
  masterId: number,
  selectedIds: Iterable<string | number>,
): { id_pengajuan: number; detail_ids: number[] } {
  const detailIds = [...selectedIds]
    .map((value) => Number(value))
    .filter((value) => Number.isFinite(value) && value > 0);

  return { id_pengajuan: masterId, detail_ids: detailIds };
}
