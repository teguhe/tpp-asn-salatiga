/**
 * Struktur navigasi Sidebar (design.md §4 & §5.3).
 * Setiap label memakai kunci i18n; item dengan `roles` hanya dirender
 * untuk peran tersebut (mis. Periode Maksimal & Telegram = super_admin).
 */

import {
  Activity,
  BarChart3,
  ClipboardCheck,
  Coins,
  Database,
  FileDown,
  FileSpreadsheet,
  LayoutDashboard,
  Lock,
  Settings,
  type LucideIcon,
} from 'lucide-react';

import type { UserRole } from '@/types/auth';

export interface MenuItem {
  /** Kunci unik menu. */
  key: string;
  /** Kunci i18n label. */
  labelKey: string;
  /** Rute React Router. */
  path: string;
  /** Ikon Lucide. */
  icon: LucideIcon;
  /** Batasi tampilan menu pada peran tertentu. */
  roles?: UserRole[];
  /** Tandai fase implementasi (untuk placeholder). */
  phase?: number;
}

export interface MenuGroup {
  key: string;
  labelKey: string;
  items: MenuItem[];
}

export const MENU_GROUPS: MenuGroup[] = [
  {
    key: 'dashboard',
    labelKey: 'nav.groups.dashboard',
    items: [
      {
        key: 'dashboard',
        labelKey: 'nav.items.dashboard',
        path: '/dashboard',
        icon: LayoutDashboard,
      },
    ],
  },
  {
    key: 'process',
    labelKey: 'nav.groups.process',
    items: [
      {
        key: 'generate',
        labelKey: 'nav.items.generate',
        path: '/proses/generate',
        icon: Database,
        phase: 4,
      },
      {
        key: 'pengajuan',
        labelKey: 'nav.items.pengajuan',
        path: '/proses/pengajuan',
        icon: FileSpreadsheet,
        phase: 4,
      },
      {
        key: 'pencairan',
        labelKey: 'nav.items.pencairan',
        path: '/proses/pencairan',
        icon: ClipboardCheck,
        phase: 4,
      },
    ],
  },
  {
    key: 'master',
    labelKey: 'nav.groups.master',
    items: [
      {
        key: 'besaranTpp',
        labelKey: 'nav.items.besaranTpp',
        path: '/master/besaran-tpp',
        icon: Coins,
        phase: 4,
      },
      {
        key: 'masterBulanan',
        labelKey: 'nav.items.masterBulanan',
        path: '/master/bulanan',
        icon: FileSpreadsheet,
        phase: 4,
      },
      {
        key: 'ptkp',
        labelKey: 'nav.items.ptkp',
        path: '/master/ptkp',
        icon: Lock,
        phase: 4,
      },
      {
        key: 'masterKhusus',
        labelKey: 'nav.items.masterKhusus',
        path: '/master/khusus-pph-final',
        icon: FileSpreadsheet,
        phase: 4,
      },
    ],
  },
  {
    key: 'monitoring',
    labelKey: 'nav.groups.monitoring',
    items: [
      {
        key: 'monitoring',
        labelKey: 'nav.items.monitoring',
        path: '/monitoring',
        icon: BarChart3,
        phase: 4,
      },
      {
        key: 'activityLog',
        labelKey: 'nav.items.activityLog',
        path: '/monitoring/log-aktivitas',
        icon: Activity,
        phase: 5,
      },
    ],
  },
  {
    key: 'export',
    labelKey: 'nav.groups.export',
    items: [
      {
        key: 'exportData',
        labelKey: 'nav.items.exportData',
        path: '/export',
        icon: FileDown,
        phase: 5,
      },
    ],
  },
  {
    key: 'settings',
    labelKey: 'nav.groups.settings',
    items: [
      {
        key: 'settings',
        labelKey: 'nav.items.settings',
        path: '/setting',
        icon: Settings,
        phase: 5,
      },
    ],
  },
];

/**
 * Filter grup menu sesuai peran pengguna.
 * Grup yang seluruh item-nya tidak berhak diakses akan dibuang.
 */
export function getMenuGroupsForRole(role: UserRole | null | undefined): MenuGroup[] {
  return MENU_GROUPS.map((group) => ({
    ...group,
    items: group.items.filter((item) => !item.roles || (role ? item.roles.includes(role) : false)),
  })).filter((group) => group.items.length > 0);
}
