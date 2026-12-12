/**
 * Utilitas format angka & tanggal khas aplikasi keuangan daerah.
 *
 * PENTING: modul ini HANYA memformat tampilan. Perhitungan final
 * (TPP, PPh 21, BPJS) selalu berasal dari backend (Decimal) sesuai
 * `agents.md` — frontend dilarang menghitung ulang logika pajak.
 */

const ID_LOCALE = 'id-ID';

/**
 * Format Rupiah tanpa desimal: `Rp 15.896.000`.
 */
export function formatRupiah(value: number | string | null | undefined): string {
  if (value === null || value === undefined || value === '') {
    return 'Rp 0';
  }

  const numeric = typeof value === 'number' ? value : Number(value);

  if (!Number.isFinite(numeric)) {
    return 'Rp 0';
  }

  return `Rp ${new Intl.NumberFormat(ID_LOCALE, {
    minimumFractionDigits: 0,
    maximumFractionDigits: 0,
  }).format(numeric)}`;
}

/**
 * Format Rupiah dengan pemisah ribuan tanpa prefix (untuk grid angka).
 */
export function formatNumber(value: number | string | null | undefined, fractionDigits = 0): string {
  if (value === null || value === undefined || value === '') {
    return '0';
  }

  const numeric = typeof value === 'number' ? value : Number(value);

  if (!Number.isFinite(numeric)) {
    return '0';
  }

  return new Intl.NumberFormat(ID_LOCALE, {
    minimumFractionDigits: fractionDigits,
    maximumFractionDigits: fractionDigits,
  }).format(numeric);
}

/**
 * Format persentase: `72,75%`.
 */
export function formatPercent(value: number | null | undefined, fractionDigits = 2): string {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return '0%';
  }

  return `${new Intl.NumberFormat(ID_LOCALE, {
    minimumFractionDigits: 0,
    maximumFractionDigits: fractionDigits,
  }).format(value)}%`;
}

/**
 * Format tanggal panjang: `12 Desember 2026`.
 */
export function formatDateLong(date: Date | string | null | undefined): string {
  if (!date) {
    return '-';
  }

  const parsed = typeof date === 'string' ? new Date(date) : date;

  if (Number.isNaN(parsed.getTime())) {
    return '-';
  }

  return new Intl.DateTimeFormat(ID_LOCALE, {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  }).format(parsed);
}

/**
 * Format tanggal ringkas: `12/12/2026`.
 */
export function formatDateShort(date: Date | string | null | undefined): string {
  if (!date) {
    return '-';
  }

  const parsed = typeof date === 'string' ? new Date(date) : date;

  if (Number.isNaN(parsed.getTime())) {
    return '-';
  }

  return new Intl.DateTimeFormat(ID_LOCALE, {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  }).format(parsed);
}

/**
 * Format tanggal + jam: `12/12/2026 14:47`.
 */
export function formatDateTime(date: Date | string | null | undefined): string {
  if (!date) {
    return '-';
  }

  const parsed = typeof date === 'string' ? new Date(date) : date;

  if (Number.isNaN(parsed.getTime())) {
    return '-';
  }

  return new Intl.DateTimeFormat(ID_LOCALE, {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(parsed);
}

/**
 * Format NIP dengan pengelompokan: `19850112 201001 1 001`.
 */
export function formatNip(nip: string | null | undefined): string {
  if (!nip) {
    return '-';
  }

  const clean = nip.replace(/\D/g, '');

  if (clean.length !== 18) {
    return nip;
  }

  return `${clean.slice(0, 8)} ${clean.slice(8, 14)} ${clean.slice(14, 15)} ${clean.slice(15)}`;
}

/**
 * Label periode `YYYY-MM` menjadi `Desember 2026`.
 */
export function formatPeriod(period: string | null | undefined): string {
  if (!period) {
    return '-';
  }

  const match = /^(\d{4})-(\d{2})$/.exec(period);

  if (!match) {
    return period;
  }

  const year = Number(match[1]);
  const month = Number(match[2]);

  // Periode 13 = TPP THR, 14 = TPP Gaji ke-13 (prd.md §1.2).
  if (month === 13) {
    return `TPP THR ${year}`;
  }

  if (month === 14) {
    return `TPP Gaji 13 ${year}`;
  }

  const date = new Date(year, month - 1, 1);

  return new Intl.DateTimeFormat(ID_LOCALE, { month: 'long', year: 'numeric' }).format(date);
}

/**
 * Ambil inisial nama untuk fallback avatar (maks. 2 huruf).
 */
export function getInitials(name: string | null | undefined): string {
  if (!name) {
    return '?';
  }

  return name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part.charAt(0).toUpperCase())
    .join('');
}
