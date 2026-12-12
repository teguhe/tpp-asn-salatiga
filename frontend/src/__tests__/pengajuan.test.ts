import { describe, expect, it } from 'vitest';

import {
  buildDetailPayload,
  draftChanged,
  draftFromDetail,
  sumDetail,
  toNumber,
} from '@/lib/pengajuan';
import type { PengajuanDetailRow } from '@/types/pengajuan';

function makeDetail(overrides: Partial<PengajuanDetailRow> = {}): PengajuanDetailRow {
  return {
    id: 1,
    nip: '198501012010011001',
    nama: 'Ahmad',
    jenis_asn: 'PNS',
    tl1: 1,
    tl2: 0,
    tl3: 0,
    tl4: 0,
    psw1: 0,
    psw2: 0,
    psw3: 0,
    psw4: 0,
    tmk: 2,
    hari_kerja: 20,
    hari_hadir: 18,
    persentase_kehadiran: '90.00',
    potongan_kehadiran_dk_pct: '0.00',
    jasa_pelayanan: '500000.00',
    zakat: '0.00',
    tpp_bruto_awal: '10000000.00',
    prk_persen: '70.00',
    dk_persen: '30.00',
    tpp_diperhitungkan: '9000000.00',
    pph21_tpp: '400000.00',
    pph21_final_jaspel: '0.00',
    pph21_kelebihan_bayar: '0.00',
    bpjs_ppu_1pct: '90000.00',
    bpjs_apbd_4pct: '360000.00',
    tpp_diterima: '8410000.00',
    calculated_at: '2026-12-12T00:00:00Z',
    ...overrides,
  };
}

describe('toNumber', () => {
  it('mengonversi string Decimal API', () => {
    expect(toNumber('8410000.00')).toBe(8_410_000);
    expect(toNumber(500)).toBe(500);
  });

  it('mengembalikan 0 untuk nilai kosong/invalid', () => {
    expect(toNumber(null)).toBe(0);
    expect(toNumber(undefined)).toBe(0);
    expect(toNumber('')).toBe(0);
    expect(toNumber('bukan-angka')).toBe(0);
  });
});

describe('draftFromDetail', () => {
  it('memetakan kolom input', () => {
    const draft = draftFromDetail(makeDetail());

    expect(draft.tl1).toBe(1);
    expect(draft.tmk).toBe(2);
    expect(draft.hari_kerja).toBe(20);
    expect(draft.persentase_kehadiran).toBe(90);
    expect(draft.jasa_pelayanan).toBe(500_000);
  });

  it('persentase null tetap null', () => {
    const draft = draftFromDetail(makeDetail({ persentase_kehadiran: null }));

    expect(draft.persentase_kehadiran).toBeNull();
  });
});

describe('draftChanged', () => {
  it('false bila tidak berubah', () => {
    const detail = makeDetail();

    expect(draftChanged(detail, draftFromDetail(detail))).toBe(false);
  });

  it('true bila satu kolom berubah', () => {
    const detail = makeDetail();
    const draft = { ...draftFromDetail(detail), tmk: 5 };

    expect(draftChanged(detail, draft)).toBe(true);
  });
});

describe('buildDetailPayload', () => {
  it('hanya baris berubah', () => {
    const first = makeDetail();
    const second = makeDetail({ id: 2, nip: '199003152015032002' });
    const drafts = new Map([
      [1, { ...draftFromDetail(first), tl1: 3 }],
      [2, draftFromDetail(second)],
    ]);

    const payload = buildDetailPayload([first, second], drafts);

    expect(payload).toHaveLength(1);
    expect(payload[0]).toMatchObject({ id: 1, tl1: 3 });
  });

  it('array kosong tanpa draf', () => {
    expect(buildDetailPayload([makeDetail()], new Map())).toEqual([]);
  });
});

describe('sumDetail', () => {
  it('menjumlahkan nominal terpilih', () => {
    const details = [makeDetail(), makeDetail({ id: 2, tpp_diterima: '1000000.00' })];

    expect(sumDetail(details, 'tpp_diterima')).toBe(9_410_000);
    expect(sumDetail(details, 'tpp_diperhitungkan')).toBe(18_000_000);
    expect(sumDetail(details, 'pph21_tpp')).toBe(800_000);
  });
});
