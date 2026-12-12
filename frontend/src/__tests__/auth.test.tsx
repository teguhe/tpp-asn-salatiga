import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import '@/i18n';
import App from '@/App';

const MOCK_LOGOUT_KEY = 'tpp.mock.signed_out';

const DASHBOARD_SUMMARY = {
  context: {
    user_email: 'teguhe@gmail.com',
    user_name: 'Teguh Prasetyo',
    role: 'super_admin',
    unit_id: null,
    periode: '2026-12',
    max_period: '2027-12',
    maintenance_mode: false,
    ptkp_tahun: 2026,
    ptkp_locked: false,
  },
  kpi: {
    total_users: 1,
    active_users: 1,
    users_by_role: { super_admin: 1 },
    total_periods: 0,
    first_period: null,
    last_period: null,
  },
  stats: {
    total_tpp_bruto: '0.00',
    total_tpp_diperhitungkan: '0.00',
    total_tpp_netto: '0.00',
    total_pph21: '0.00',
    total_bpjs_ppu: '0.00',
    total_bpjs_apbd: '0.00',
    jumlah_pengajuan: 0,
    jumlah_pengajuan_locked: 0,
    jumlah_pencairan_approved: 0,
    jumlah_asn_dicairkan: 0,
  },
  per_opd: [],
  generated_at: '2026-12-12T00:00:00Z',
};

function stubFetch() {
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => ({
      ok: true,
      status: 200,
      text: async () => JSON.stringify(DASHBOARD_SUMMARY),
    })),
  );
}

beforeEach(() => {
  window.sessionStorage.setItem(MOCK_LOGOUT_KEY, 'true');
  window.history.pushState({}, '', '/login');
  stubFetch();
});

afterEach(() => {
  vi.unstubAllGlobals();
  window.sessionStorage.clear();
  window.history.pushState({}, '', '/');
});

describe('Halaman Login', () => {
  it('menampilkan form login Google + tombol mock saat belum login', async () => {
    render(<App />);

    expect(await screen.findByText('Masuk ke e-TPP ASN')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Masuk dengan Google/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Mode Mock/i })).toBeInTheDocument();
    expect(
      screen.getAllByText(/Pemerintah Kota Salatiga/i).length,
    ).toBeGreaterThan(0);
  });

  it('mock sign-in mengarahkan ke Dashboard', async () => {
    render(<App />);

    const mockButton = await screen.findByRole('button', { name: /Mode Mock/i });
    fireEvent.click(mockButton);

    expect(await screen.findByRole('link', { name: /Dashboard/i })).toBeInTheDocument();
  });
});
