import { render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import '@/i18n';
import App from '@/App';

const DASHBOARD_SUMMARY = {
  context: {
    user_email: 'teguhe@gmail.com',
    user_name: 'Teguh Prasetyo',
    role: 'super_admin',
    unit_id: 'SETDA',
    periode: '2026-12',
    max_period: '2027-12',
    maintenance_mode: false,
    ptkp_tahun: 2026,
    ptkp_locked: true,
  },
  kpi: {
    total_users: 12,
    active_users: 10,
    users_by_role: { super_admin: 1, admin_opd: 11 },
    total_periods: 14,
    first_period: '2026-01',
    last_period: '2026-14',
  },
  stats: {
    total_tpp_bruto: '10000000.00',
    total_tpp_diperhitungkan: '9000000.00',
    total_tpp_netto: '8400000.00',
    total_pph21: '500000.00',
    total_bpjs_ppu: '100000.00',
    total_bpjs_apbd: '400000.00',
    jumlah_pengajuan: 2,
    jumlah_pengajuan_locked: 1,
    jumlah_pencairan_approved: 1,
    jumlah_asn_dicairkan: 1,
  },
  per_opd: [
    {
      unit_id: 'DINKES',
      nama_unit: 'Dinas Kesehatan',
      jumlah_pengajuan: 2,
      jumlah_locked: 1,
      jumlah_asn: 1,
      tpp_bruto: '9000000.00',
      tpp_diterima: '8410000.00',
      jumlah_cair: 1,
      persen_cair: '100.00',
    },
  ],
  generated_at: '2026-12-12T00:00:00Z',
};

function stubDashboardApi() {
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => ({
      ok: true,
      status: 200,
      text: async () => JSON.stringify(DASHBOARD_SUMMARY),
    })),
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  window.history.pushState({}, '', '/');
});

describe('App Shell + Dashboard', () => {
  it('merender Top Utility Bar, Sidebar, dan Executive Context', async () => {
    stubDashboardApi();
    render(<App />);

    // Executive Context Header Strip (sapaan personal).
    expect(await screen.findByText(/Selamat Datang/i)).toBeInTheDocument();

    // Sidebar & top bar.
    expect(screen.getByRole('link', { name: /Dashboard/i })).toBeInTheDocument();
    expect(
      screen.getAllByRole('link', { name: /Penetapan Pencairan/i }).length,
    ).toBeGreaterThan(0);
    expect(screen.getByRole('button', { name: 'ID' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'EN' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Menu profil/i })).toBeInTheDocument();
  });

  it('menampilkan 4 KPI dan progres OPD dari API', async () => {
    stubDashboardApi();
    render(<App />);

    expect(await screen.findByText('Jumlah User')).toBeInTheDocument();
    expect(screen.getByText('Jumlah Periode')).toBeInTheDocument();
    expect(screen.getByText('Periode Awal')).toBeInTheDocument();
    expect(screen.getByText('Periode Akhir')).toBeInTheDocument();

    // Baris OPD pada grid progres.
    expect(await screen.findByText('DINKES')).toBeInTheDocument();
    expect(screen.getByText('Dinas Kesehatan')).toBeInTheDocument();
  });
});

describe('Halaman status fondasi (rute /status)', () => {
  it('merender pratinjau CompactDataGrid', async () => {
    window.history.pushState({}, '', '/status');
    render(<App />);

    expect(
      await screen.findByRole('heading', { level: 1, name: /Fondasi Phase 1 Selesai/i }),
    ).toBeInTheDocument();
    expect(screen.getByText('Ahmad Fauzi, S.Kom.')).toBeInTheDocument();
    expect(screen.getByRole('navigation', { name: /Pagination/i })).toBeInTheDocument();
  });
});
