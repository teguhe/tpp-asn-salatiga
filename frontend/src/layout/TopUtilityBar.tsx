import { CalendarDays, PanelLeftClose, PanelLeftOpen } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { Badge } from '@/components/ui/Badge';
import { formatPeriod } from '@/lib/format';
import { cn } from '@/lib/utils';

import { LanguageSwitcher } from './LanguageSwitcher';
import { ThemeToggle } from './ThemeToggle';
import { UserProfileDropdown } from './UserProfileDropdown';

interface TopUtilityBarProps {
  collapsed: boolean;
  onToggleCollapse: () => void;
  onOpenMobile: () => void;
  onOpenAbout: () => void;
  /** Periode aktif berformat `YYYY-MM`. */
  period: string;
}

/**
 * Top Utility Bar (design.md §4.1, §5.2) — tinggi tetap `48px`.
 * Kiri: toggle sidebar + brand + pill periode aktif.
 * Kanan: switch bahasa ID|EN, toggle tema, dropdown profil Google.
 */
export function TopUtilityBar({
  collapsed,
  onToggleCollapse,
  onOpenMobile,
  onOpenAbout,
  period,
}: TopUtilityBarProps) {
  const { t } = useTranslation();

  return (
    <header className="sticky top-0 z-topbar flex h-topbar shrink-0 items-center gap-2 border-b border-rule bg-header px-2">
      {/* Toggle sidebar (desktop) */}
      <button
        type="button"
        onClick={onToggleCollapse}
        className="btn-icon hidden lg:inline-flex"
        aria-label={t('topbar.toggleSidebar')}
        title={t('topbar.toggleSidebar')}
        aria-pressed={collapsed}
      >
        {collapsed ? (
          <PanelLeftOpen className="h-4 w-4" aria-hidden="true" />
        ) : (
          <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
        )}
      </button>

      {/* Toggle sidebar (mobile) */}
      <button
        type="button"
        onClick={onOpenMobile}
        className="btn-icon lg:hidden"
        aria-label={t('topbar.toggleSidebar')}
        title={t('topbar.toggleSidebar')}
      >
        <PanelLeftOpen className="h-4 w-4" aria-hidden="true" />
      </button>

      {/* Brand */}
      <div className="flex min-w-0 items-center gap-1.5">
        <span className="hidden truncate text-[12.5px] font-bold text-content-primary sm:block">
          {t('app.shortName')}
        </span>
        <span className="hidden text-[11px] text-content-muted md:block">
          — {t('topbar.brandSubtitle')}
        </span>
      </div>

      {/* Pill periode aktif */}
      <span
        className={cn(
          'ml-1 inline-flex h-6 shrink-0 items-center gap-1 rounded-sm border border-rule bg-surface-alt px-1.5',
          'text-[11px] font-medium text-content-secondary',
        )}
        title={t('app.activePeriod')}
      >
        <CalendarDays className="h-3 w-3" aria-hidden="true" />
        <span className="hidden sm:inline">{t('app.activePeriod')}:</span>
        <span className="font-mono-num text-content-primary">{formatPeriod(period)}</span>
      </span>

      {/* Aksi kanan */}
      <div className="ml-auto flex items-center gap-1">
        <LanguageSwitcher className="mr-0.5" />

        <ThemeToggle />

        <span className="mx-0.5 h-5 w-px bg-rule" aria-hidden="true" />

        <UserProfileDropdown onOpenAbout={onOpenAbout} />

        {/* Badge build (desktop) */}
        <Badge variant="neutral" className="ml-1 hidden xl:inline-flex">
          <span className="font-mono-num">{period}</span>
        </Badge>
      </div>
    </header>
  );
}
