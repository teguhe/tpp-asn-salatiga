import type { Config } from 'tailwindcss';

/**
 * e-TPP ASN Pemerintah Kota Salatiga — Tailwind Configuration
 * Seluruh warna dipetakan ke CSS Custom Properties di `src/styles/tokens.css`
 * sehingga tema Light/Dark dapat berganti instan tanpa rebuild.
 */
const config: Config = {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: 'var(--bg-canvas)',
        surface: {
          DEFAULT: 'var(--bg-surface)',
          alt: 'var(--bg-surface-alt)',
        },
        sidebar: 'var(--bg-sidebar)',
        header: 'var(--bg-header)',
        rule: {
          DEFAULT: 'var(--border-default)',
          strong: 'var(--border-strong)',
        },
        content: {
          primary: 'var(--text-primary)',
          secondary: 'var(--text-secondary)',
          muted: 'var(--text-muted)',
        },
        accent: {
          DEFAULT: 'var(--accent-primary)',
          hover: 'var(--accent-hover)',
          subtle: 'var(--accent-subtle)',
        },
        selected: 'var(--row-selected)',
        success: {
          DEFAULT: 'var(--color-success)',
          bg: 'var(--color-success-bg)',
        },
        warning: {
          DEFAULT: 'var(--color-warning)',
          bg: 'var(--color-warning-bg)',
        },
        danger: {
          DEFAULT: 'var(--color-danger)',
          bg: 'var(--color-danger-bg)',
          solid: 'var(--color-danger-solid)',
        },
        info: {
          DEFAULT: 'var(--color-info)',
          bg: 'var(--color-info-bg)',
        },
      },
      fontFamily: {
        sans: [
          '"Plus Jakarta Sans"',
          'Inter',
          'system-ui',
          '-apple-system',
          'Segoe UI',
          'sans-serif',
        ],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      fontSize: {
        'page-title': ['1.125rem', { lineHeight: '1.25', letterSpacing: '-0.015em', fontWeight: '700' }],
        'panel-title': ['0.84375rem', { lineHeight: '1.3', letterSpacing: '-0.01em', fontWeight: '600' }],
        'section-title': ['0.78125rem', { lineHeight: '1.35', fontWeight: '600' }],
        'grid-header': ['0.6875rem', { lineHeight: '1.25', letterSpacing: '0.04em', fontWeight: '600' }],
        'grid-cell': ['0.78125rem', { lineHeight: '1.3' }],
        'grid-num': ['0.75rem', { lineHeight: '1.3', fontWeight: '500' }],
        badge: ['0.6875rem', { lineHeight: '1.2', letterSpacing: '0.02em', fontWeight: '600' }],
      },
      borderRadius: {
        sm: 'var(--radius-sm)',
        md: 'var(--radius-md)',
        badge: 'var(--radius-badge)',
      },
      height: {
        topbar: 'var(--topbar-height)',
        row: 'var(--grid-row-height)',
        'row-header': 'var(--grid-header-height)',
      },
      width: {
        sidebar: 'var(--sidebar-width)',
        'sidebar-collapsed': 'var(--sidebar-collapsed-width)',
      },
      minWidth: {
        sidebar: 'var(--sidebar-width)',
        'sidebar-collapsed': 'var(--sidebar-collapsed-width)',
      },
      boxShadow: {
        dropdown: '0 4px 12px rgba(0, 0, 0, 0.08)',
        modal: '0 20px 45px rgba(0, 0, 0, 0.22)',
      },
      transitionDuration: {
        120: '120ms',
        180: '180ms',
      },
      zIndex: {
        sidebar: '40',
        topbar: '50',
        dropdown: '60',
        modal: '80',
        toast: '90',
      },
    },
  },
  plugins: [],
};

export default config;
