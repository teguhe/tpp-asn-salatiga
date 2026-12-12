/**
 * Metadata aplikasi (dipakai About App Modal, Top Bar, dan footer).
 * Versi & build dapat di-override lewat environment Vite.
 */

export interface RegulationRef {
  code: string;
  title: string;
}

export interface DeveloperCredit {
  name: string;
  email: string;
  telegram: string;
  telegramUrl: string;
}

const env = import.meta.env;

export const APP_META = {
  name: env.VITE_APP_NAME || 'e-TPP ASN Pemerintah Kota Salatiga',
  shortName: 'e-TPP ASN',
  version: env.VITE_APP_VERSION || '1.0.0',
  build: env.VITE_APP_BUILD || '2026.12.12-phase1',
  defaultLocale: (env.VITE_DEFAULT_LOCALE || 'id') as 'id' | 'en',
  apiBaseUrl: env.VITE_API_BASE_URL || '/api/v1',
  developer: {
    name: 'Teguh Prasetyo',
    email: 'teguhe@gmail.com',
    telegram: '@teguhe',
    telegramUrl: 'https://t.me/teguhe',
  } satisfies DeveloperCredit,
  regulations: [
    {
      code: 'Peraturan Wali Kota Salatiga No. 1 Tahun 2025',
      title: 'Pemberian Tambahan Penghasilan Pegawai ASN',
    },
    {
      code: 'Keputusan Wali Kota No. 800.1.12/491/2025',
      title: 'Basic dan Besaran TPP ASN Tahun 2026',
    },
    {
      code: 'Surat Edaran Wali Kota No. 800.1.10.3/1274',
      title: 'Teknis Pelaksanaan Pemberian TPP ASN Tahun 2026',
    },
    {
      code: 'Peraturan Pemerintah No. 9 Tahun 2026',
      title: 'Pemberian THR dan Gaji Ketiga Belas Tahun 2026',
    },
  ] satisfies RegulationRef[],
} as const;
