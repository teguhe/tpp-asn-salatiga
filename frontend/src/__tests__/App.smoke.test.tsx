import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import '@/i18n';
import App from '@/App';

describe('App Shell — smoke test Phase 1', () => {
  it('merender Top Utility Bar, Sidebar, dan halaman fondasi', async () => {
    render(<App />);

    // Halaman fondasi (rute default /dashboard).
    expect(
      await screen.findByRole('heading', { level: 1, name: /Fondasi Phase 1 Selesai/i }),
    ).toBeInTheDocument();

    // Sidebar: grup navigasi utama.
    expect(screen.getByRole('link', { name: /Dashboard/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Penetapan Pencairan/i })).toBeInTheDocument();

    // Top Utility Bar: switch bahasa ID/EN.
    expect(screen.getByRole('button', { name: 'ID' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'EN' })).toBeInTheDocument();

    // Profil pengguna (mock super admin).
    expect(screen.getByRole('button', { name: /Menu profil/i })).toBeInTheDocument();
  });

  it('merender grid pratinjau dengan footer total dan pagination', async () => {
    render(<App />);

    expect(await screen.findByText('CompactDataGrid')).toBeInTheDocument();

    // Kolom tabel pratinjau.
    expect(screen.getByRole('columnheader', { name: /NIP/i })).toBeInTheDocument();
    expect(screen.getByRole('columnheader', { name: /Status/i })).toBeInTheDocument();

    // Baris data dummy.
    expect(screen.getByText('Ahmad Fauzi, S.Kom.')).toBeInTheDocument();

    // Pagination wajib.
    expect(screen.getByRole('navigation', { name: /Pagination/i })).toBeInTheDocument();
  });
});
