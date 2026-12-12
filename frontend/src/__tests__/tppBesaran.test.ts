import { describe, expect, it } from 'vitest';

import {
  BESARAN_TEMPLATE_FILENAME,
  buildBulkPayload,
  computeTotals,
  computeTotalsWithDrafts,
  deriveStructuralJabatan,
  draftFromRow,
  effectiveNominal,
  formatMoney,
  getCurrentPeriod,
  parseMoneyInput,
  rowGrandTotal,
} from '@/lib/tppBesaran';
import type { TppBesaran } from '@/types/tpp-besaran';

function makeRow(overrides: Partial<TppBesaran> = {}): TppBesaran {
  return {
    id: 1,
    periode: '2026-12',
    induk_id: '117',
    unit_id: '120',
    jabatan_id: '120',
    jenis_jabatan: 'STRUKTURAL',
    nama_unit: 'Subbagian Umum dan Kepegawaian',
    nama_jabatan: 'Kepala Subbagian Umum dan Kepegawaian',
    beban_kerja: '1500000',
    prestasi_kerja: '1200000',
    kondisi_kerja: '800000',
    kelangkaan_profesi: '300000',
    tambahan_beban_kerja: '100000',
    tambahan_prestasi_kerja: '90000',
    tambahan_kondisi_kerja: '80000',
    tambahan_kelangkaan_profesi: '70000',
    total_reguler: '3800000',
    total_tambahan: '340000',
    total_besaran: '4140000',
    created_by: null,
    updated_by: null,
    created_at: '2026-12-12T00:00:00Z',
    updated_at: '2026-12-12T00:00:00Z',
    ...overrides,
  };
}

describe('parseMoneyInput', () => {
  it('mengambil digit dari format bertitik ribuan', () => {
    expect(parseMoneyInput('1.500.000')).toBe(1_500_000);
  });

  it('mengabaikan prefix Rp dan spasi', () => {
    expect(parseMoneyInput('Rp 2.000')).toBe(2_000);
  });

  it('mengembalikan 0 untuk input kosong', () => {
    expect(parseMoneyInput('')).toBe(0);
    expect(parseMoneyInput(null)).toBe(0);
    expect(parseMoneyInput(undefined)).toBe(0);
  });

  it('menolak nilai negatif (dianggap 0)', () => {
    expect(parseMoneyInput('-5')).toBe(0);
  });

  it('menerima number', () => {
    expect(parseMoneyInput(750_000)).toBe(750_000);
    expect(parseMoneyInput(Number.NaN)).toBe(0);
  });
});

describe('formatMoney', () => {
  it('memformat dengan pemisah ribuan', () => {
    expect(formatMoney(1_500_000)).toBe('1.500.000');
  });

  it('menerima string desimal dari API', () => {
    expect(formatMoney('1500000.00')).toBe('1.500.000');
  });

  it('menampilkan 0 untuk nilai kosong', () => {
    expect(formatMoney(0)).toBe('0');
    expect(formatMoney(null)).toBe('0');
  });
});

describe('agregasi nominal', () => {
  it('rowGrandTotal menjumlahkan 8 komponen', () => {
    expect(rowGrandTotal(makeRow())).toBe(4_140_000);
  });

  it('computeTotals menghitung per komponen dan grand total', () => {
    const totals = computeTotals([makeRow(), makeRow({ id: 2 })]);

    expect(totals.beban_kerja).toBe(3_000_000);
    expect(totals.tambahan_kelangkaan_profesi).toBe(140_000);
    expect(totals.grandTotal).toBe(8_280_000);
  });

  it('computeTotalsWithDrafts memakai nilai draf', () => {
    const row = makeRow();
    const drafts = new Map([[row.id, { ...draftFromRow(row), beban_kerja: 2_000_000 }]]);
    const totals = computeTotalsWithDrafts([row], drafts);

    expect(totals.beban_kerja).toBe(2_000_000);
    expect(totals.grandTotal).toBe(4_640_000);
  });

  it('effectiveNominal memprioritaskan draf', () => {
    const row = makeRow();
    const draft = { ...draftFromRow(row), kondisi_kerja: 5_000 };

    expect(effectiveNominal(row, 'kondisi_kerja', undefined)).toBe(800_000);
    expect(effectiveNominal(row, 'kondisi_kerja', draft)).toBe(5_000);
  });
});

describe('buildBulkPayload', () => {
  it('hanya menyertakan baris yang berubah', () => {
    const row = makeRow();
    const other = makeRow({ id: 2, jabatan_id: '121' });
    const drafts = new Map([[row.id, { ...draftFromRow(row), prestasi_kerja: 1_300_000 }]]);

    const payload = buildBulkPayload([row, other], drafts);

    expect(payload).toHaveLength(1);
    expect(payload[0]).toMatchObject({
      id: 1,
      periode: '2026-12',
      induk_id: '117',
      unit_id: '120',
      jabatan_id: '120',
      jenis_jabatan: 'STRUKTURAL',
      prestasi_kerja: '1300000',
    });
  });

  it('mengembalikan array kosong bila tidak ada draf', () => {
    expect(buildBulkPayload([makeRow()], new Map())).toEqual([]);
  });
});

describe('getCurrentPeriod', () => {
  it('berformat YYYY-MM', () => {
    expect(getCurrentPeriod()).toMatch(/^\d{4}-(0[1-9]|1[0-2])$/);
  });
});

describe('deriveStructuralJabatan', () => {
  it('menambahkan Kepala untuk dinas/badan', () => {
    expect(deriveStructuralJabatan('Dinas Kebudayaan dan Pariwisata')).toBe(
      'Kepala Dinas Kebudayaan dan Pariwisata',
    );
    expect(deriveStructuralJabatan('Badan Kepegawaian dan Pengembangan Sumber Daya Manusia')).toBe(
      'Kepala Badan Kepegawaian dan Pengembangan Sumber Daya Manusia',
    );
  });

  it('mengikuti pola unit kerja di bawah OPD', () => {
    expect(deriveStructuralJabatan('Sekretariat Dinas Kesehatan')).toBe(
      'Sekretaris Dinas Kesehatan',
    );
    expect(deriveStructuralJabatan('Bidang Kebudayaan')).toBe('Kepala Bidang Kebudayaan');
    expect(deriveStructuralJabatan('Subbagian Umum dan Kepegawaian')).toBe(
      'Kepala Subbagian Umum dan Kepegawaian',
    );
    expect(deriveStructuralJabatan('Seksi Kelaikan Kendaraan')).toBe(
      'Kepala Seksi Kelaikan Kendaraan',
    );
    expect(deriveStructuralJabatan('Kelurahan Blotongan')).toBe('Lurah Blotongan');
  });

  it('tidak menggandakan gelar yang sudah ada', () => {
    expect(deriveStructuralJabatan('Asisten Administrasi Umum')).toBe(
      'Asisten Administrasi Umum',
    );
    expect(deriveStructuralJabatan('Inspektur Pembantu I')).toBe('Inspektur Pembantu I');
  });

  it('mengembalikan string kosong untuk nama kosong', () => {
    expect(deriveStructuralJabatan('   ')).toBe('');
  });
});

describe('BESARAN_TEMPLATE_FILENAME', () => {
  it('menyediakan template terpisah per jenis jabatan', () => {
    expect(BESARAN_TEMPLATE_FILENAME.STRUKTURAL).toContain('struktural');
    expect(BESARAN_TEMPLATE_FILENAME.FUNGSIONAL).toContain('fungsional');
    expect(BESARAN_TEMPLATE_FILENAME.PELAKSANA).toContain('pelaksana');
  });
});
