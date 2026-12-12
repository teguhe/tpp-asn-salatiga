/**
 * Utilitas Master Besaran TPP (parsing input, format, dan agregasi).
 *
 * PENTING: agregasi di sini HANYA untuk tampilan ringkasan. Perhitungan
 * final (TPP, PPh 21, BPJS) selalu berasal dari backend (`agents.md` §1.2).
 */

import {
  NOMINAL_FIELDS,
  type JenisJabatan,
  type NominalField,
  type NominalState,
  type NominalTotals,
  type TppBesaran,
  type TppBesaranBulkItem,
  type TppBesaranDraft,
} from '@/types/tpp-besaran';

/** Nilai awal 8 komponen nominal pada form besaran. */
export const EMPTY_NOMINALS: NominalState = {
  beban_kerja: 0,
  prestasi_kerja: 0,
  kondisi_kerja: 0,
  kelangkaan_profesi: 0,
  tambahan_beban_kerja: 0,
  tambahan_prestasi_kerja: 0,
  tambahan_kondisi_kerja: 0,
  tambahan_kelangkaan_profesi: 0,
};

export const JENIS_JABATAN_LABEL: Record<JenisJabatan, string> = {
  STRUKTURAL: 'Struktural',
  FUNGSIONAL: 'Fungsional',
  PELAKSANA: 'Pelaksana',
};

export const NOMINAL_LABEL: Record<NominalField, string> = {
  beban_kerja: 'Beban Kerja',
  prestasi_kerja: 'Prestasi Kerja',
  kondisi_kerja: 'Kondisi Kerja',
  kelangkaan_profesi: 'Kelangkaan Profesi',
  tambahan_beban_kerja: 'Tambahan Beban Kerja',
  tambahan_prestasi_kerja: 'Tambahan Prestasi Kerja',
  tambahan_kondisi_kerja: 'Tambahan Kondisi Kerja',
  tambahan_kelangkaan_profesi: 'Tambahan Kelangkaan Profesi',
};

/**
 * Ubah input pengguna (`1.500.000`, `1,500,000`, `Rp 1.500.000`) menjadi number.
 * Hanya digit yang diambil; nilai negatif dianggap 0.
 */
export function parseMoneyInput(input: string | number | null | undefined): number {
  if (input === null || input === undefined) {
    return 0;
  }

  if (typeof input === 'number') {
    return Number.isFinite(input) && input > 0 ? Math.trunc(input) : 0;
  }

  const cleaned = input.trim();

  if (cleaned.startsWith('-')) {
    return 0;
  }

  const digits = cleaned.replace(/\D/g, '');

  if (!digits) {
    return 0;
  }

  const parsed = Number(digits);

  return Number.isFinite(parsed) ? parsed : 0;
}

/**
 * Konversi nilai API (`"1500000.00"`) atau input terformat menjadi number.
 * Mendukung dua bentuk: desimal API dan pemisah ribuan `1.500.000`.
 */
export function toNumber(value: number | string | null | undefined): number {
  if (value === null || value === undefined) {
    return 0;
  }

  if (typeof value === 'number') {
    return Number.isFinite(value) ? value : 0;
  }

  const numeric = Number(value);

  if (Number.isFinite(numeric)) {
    return numeric;
  }

  return parseMoneyInput(value);
}

/**
 * Format number menjadi string bertitik ribuan (`1.500.000`).
 */
export function formatMoney(value: number | string | null | undefined): string {
  const numeric = toNumber(value);

  return new Intl.NumberFormat('id-ID', {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(numeric);
}

/**
 * Nilai nominal baris (string API) menjadi number.
 */
export function rowNominal(row: TppBesaran, field: NominalField): number {
  return toNumber(row[field]);
}

/**
 * Total per baris (8 komponen).
 */
export function rowGrandTotal(row: TppBesaran): number {
  return NOMINAL_FIELDS.reduce((total, field) => total + rowNominal(row, field), 0);
}

/**
 * Agregasi total per komponen dari daftar baris.
 */
export function computeTotals(rows: TppBesaran[]): NominalTotals {
  const totals = Object.fromEntries(NOMINAL_FIELDS.map((field) => [field, 0])) as Record<
    NominalField,
    number
  >;

  for (const row of rows) {
    for (const field of NOMINAL_FIELDS) {
      totals[field] += rowNominal(row, field);
    }
  }

  const grandTotal = NOMINAL_FIELDS.reduce((sum, field) => sum + totals[field], 0);

  return { ...totals, grandTotal };
}

/**
 * Draf kosong dengan nilai awal dari sebuah baris.
 */
export function draftFromRow(row: TppBesaran): TppBesaranDraft {
  return Object.fromEntries(
    NOMINAL_FIELDS.map((field) => [field, rowNominal(row, field)]),
  ) as TppBesaranDraft;
}

/**
 * Total dari draf (bila ada) atau baris asli.
 */
export function effectiveNominal(
  row: TppBesaran,
  field: NominalField,
  draft: TppBesaranDraft | undefined,
): number {
  return draft ? draft[field] : rowNominal(row, field);
}

/**
 * Agregasi total dengan mempertimbangkan draf yang belum disimpan.
 */
export function computeTotalsWithDrafts(
  rows: TppBesaran[],
  drafts: Map<number, TppBesaranDraft>,
): NominalTotals {
  const totals = Object.fromEntries(NOMINAL_FIELDS.map((field) => [field, 0])) as Record<
    NominalField,
    number
  >;

  for (const row of rows) {
    const draft = drafts.get(row.id);

    for (const field of NOMINAL_FIELDS) {
      totals[field] += effectiveNominal(row, field, draft);
    }
  }

  const grandTotal = NOMINAL_FIELDS.reduce((sum, field) => sum + totals[field], 0);

  return { ...totals, grandTotal };
}

/**
 * Bangun payload bulk dari baris + draf.
 */
export function buildBulkPayload(
  rows: TppBesaran[],
  drafts: Map<number, TppBesaranDraft>,
): TppBesaranBulkItem[] {
  return rows
    .filter((row) => drafts.has(row.id))
    .map((row) => {
      const draft = drafts.get(row.id) as TppBesaranDraft;
      const nominals = Object.fromEntries(
        NOMINAL_FIELDS.map((field) => [field, String(draft[field])]),
      ) as Record<NominalField, string>;

      return {
        id: row.id,
        periode: row.periode,
        induk_id: row.induk_id,
        unit_id: row.unit_id,
        jabatan_id: row.jabatan_id,
        jenis_jabatan: row.jenis_jabatan,
        nama_unit: row.nama_unit,
        nama_jabatan: row.nama_jabatan,
        ...nominals,
      };
    });
}

/** Nama berkas template per jenis jabatan (harus sama dengan backend). */
export const BESARAN_TEMPLATE_FILENAME: Record<JenisJabatan, string> = {
  STRUKTURAL: 'master_tpp_besaran_struktural_template.xlsx',
  FUNGSIONAL: 'master_tpp_besaran_fungsional_template.xlsx',
  PELAKSANA: 'master_tpp_besaran_pelaksana_template.xlsx',
};

const STRUCTURAL_PREFIX_RULES: ReadonlyArray<readonly [RegExp, string]> = [
  [/^Sekretariat\s+/i, 'Sekretaris '],
  [/^Bidang\s+/i, 'Kepala Bidang '],
  [/^Subbidang\s+/i, 'Kepala Subbidang '],
  [/^Subbagian\s+/i, 'Kepala Subbagian '],
  [/^Bagian\s+/i, 'Kepala Bagian '],
  [/^Seksi\s+/i, 'Kepala Seksi '],
  [/^Kelurahan\s+/i, 'Lurah '],
  [/^UPTD\s+/i, 'Kepala UPTD '],
  [/^Puskesmas\s+/i, 'Kepala Puskesmas '],
];

/** Awalan nama unit yang TIDAK perlu ditambah kata "Kepala". */
const STRUCTURAL_TITLE_PREFIXES = [
  'asisten',
  'inspektur',
  'camat',
  'lurah',
  'sekretaris',
  'kepala',
  'kepala dinas',
  'kepala badan',
];

/**
 * Tebak nama jabatan struktural dari nama unit (bantuan isi otomatis;
 * hasil akhir tetap bisa disunting pengguna).
 */
export function deriveStructuralJabatan(namaUnit: string): string {
  const name = namaUnit.trim();

  if (!name) {
    return '';
  }

  for (const [pattern, replacement] of STRUCTURAL_PREFIX_RULES) {
    if (pattern.test(name)) {
      return name.replace(pattern, replacement);
    }
  }

  const lower = name.toLowerCase();

  if (STRUCTURAL_TITLE_PREFIXES.some((prefix) => lower.startsWith(prefix))) {
    return name;
  }

  return `Kepala ${name}`;
}

/**
 * Periode bulan berjalan berformat `YYYY-MM`.
 */
export function getCurrentPeriod(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, '0');

  return `${now.getFullYear()}-${month}`;
}
