import { Link, useLocation } from 'react-router-dom';

import { Construction } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { Badge } from '@/components/ui/Badge';
import { MENU_GROUPS } from '@/config/menu';

function findPhaseForPath(pathname: string): number | undefined {
  for (const group of MENU_GROUPS) {
    for (const item of group.items) {
      if (item.path === pathname) {
        return item.phase ?? 1;
      }
    }
  }

  return undefined;
}

/**
 * Placeholder untuk rute yang halaman fungsionalnya dibangun pada
 * phase berikutnya (Phase 4–5 sesuai `tasks.md`).
 */
export function PlaceholderPage() {
  const { t } = useTranslation();
  const location = useLocation();
  const phase = findPhaseForPath(location.pathname);

  return (
    <div className="flex min-h-[60vh] items-center justify-center">
      <div className="w-full max-w-lg rounded-md border border-rule bg-surface p-6 text-center shadow-dropdown">
        <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-accent-subtle">
          <Construction className="h-5 w-5" style={{ color: 'var(--accent-primary)' }} aria-hidden="true" />
        </div>

        <h1 className="text-page-title text-content-primary">{t('common.comingSoon')}</h1>

        <p className="mx-auto mt-1.5 max-w-sm text-[12.5px] leading-relaxed text-content-secondary">
          {t('placeholder.description')}
        </p>

        {phase ? (
          <div className="mt-3 flex items-center justify-center gap-1.5">
            <span className="text-[11.5px] text-content-muted">{t('placeholder.phase')}</span>
            <Badge variant="accent">Phase {phase}</Badge>
          </div>
        ) : null}

        <p className="mt-2 font-mono-num text-[11px] text-content-muted">{location.pathname}</p>

        <Link to="/dashboard" className="btn btn-primary mt-4">
          {t('placeholder.backHome')}
        </Link>
      </div>
    </div>
  );
}
