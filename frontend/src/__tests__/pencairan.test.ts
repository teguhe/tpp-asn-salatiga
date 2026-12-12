import { describe, expect, it } from 'vitest';

import {
  approvedNipSet,
  buildApprovePayload,
  eligibleRows,
  isRowApproved,
  summarizeSelection,
} from '@/lib/pencairan';
import type { PengajuanDetailRow } from '@/types/pengajuan';

function makeDetail(overrides: Partial<PengajuanDetailRow> = {}): PengajuanDetailRow {
  return {
    id: 1,
    nip: '198501012010011001',
    nama: 'Ahmad',
    jenis_asn: 'PNS',
    tl1: 0,
    tl2: 0,
    tl3: 0,
    tl4: 0,
    psw1: 0,
    psw2: 0,
    psw3: 0,
    psw4: 0,
    tmk: 0,
    hari_kerja: 20,
    hari_hadir: 20,
    persentase_kehadiran: '100.00',
    potongan_kehadiran_dk_pct: '0.00',
    jasa_pelayanan: '0.00',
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

describe('approvedNipSet', () => {
  it('membuat set dari daftar NIP (trim)', () => {
    const set = approvedNipSet([' 111 ', '222']);

    expect(set.has('111')).toBe(true);
    expect(set.has('222')).toBe(true);
  });
});

describe('isRowApproved', () => {
  it('true bila NIP sudah ditetapkan', () => {
    const approved = approvedNipSet([makeDetail().nip]);

    expect(isRowApproved(makeDetail(), approved)).toBe(true);
  });

  it('false bila belum', () => {
    expect(isRowApproved(makeDetail(), new Set())).toBe(false);
  });
});

describe('eligibleRows', () => {
  it('menyaring baris yang sudah ditetapkan', () => {
    const approved = approvedNipSet(['198501012010011001']);
    const rows = [makeDetail(), makeDetail({ id: 2, nip: '199003152015032002' })];

    const eligible = eligibleRows(rows, approved);

    expect(eligible).toHaveLength(1);
    expect(eligible[0].nip).toBe('199003152015032002');
  });
});

describe('summarizeSelection', () => {
  it('menjumlahkan nominal terpilih', () => {
    const summary = summarizeSelection([makeDetail(), makeDetail({ id: 2 })]);

    expect(summary.count).toBe(2);
    expect(summary.bruto).toBe(18_000_000);
    expect(summary.pph21).toBe(800_000);
    expect(summary.bpjs).toBe(900_000);
    expect(summary.diterima).toBe(16_820_000);
  });

  it('kosong menghasilkan nol', () => {
    const summary = summarizeSelection([]);

    expect(summary.count).toBe(0);
    expect(summary.bruto).toBe(0);
  });
});

describe('buildApprovePayload', () => {
  it('mengubah id menjadi angka valid', () => {
    const payload = buildApprovePayload(10, ['1', '2', 'abc', '-3']);

    expect(payload.id_pengajuan).toBe(10);
    expect(payload.detail_ids).toEqual([1, 2]);
  });

  it('menerima Set', () => {
    const payload = buildApprovePayload(5, new Set(['7', '8']));

    expect(payload.detail_ids).toEqual([7, 8]);
  });
});
