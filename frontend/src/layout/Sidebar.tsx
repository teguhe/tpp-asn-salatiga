import { Info, PanelLeftClose } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { NavLink } from 'react-router-dom';

import { APP_META } from '@/config/app';
import { getMenuGroupsForRole } from '@/config/menu';
import { useAuth } from '@/context/AuthContext';
import { cn } from '@/lib/utils';

interface SidebarProps {
  /** Mode desktop: icon-only rail (56px) vs expanded (244px). */
  collapsed: boolean;
  /** Mode mobile/tablet: drawer terbuka. */
  mobileOpen: boolean;
  onMobileClose: () => void;
  onOpenAbout: () => void;
}

/**
 * Collapsible Sidebar (design.md §4, §5.3).
 * - Desktop expanded 244px / collapsed 56px (icon-only + tooltip)
 * - Mobile (< 1024px): slide-over drawer dengan backdrop
 * - State collapsed disimpan di `localStorage.sidebar_collapsed`
 */
export function Sidebar({ collapsed, mobileOpen, onMobileClose, onOpenAbout }: SidebarProps) {
  const { t } = useTranslation();
  const { user } = useAuth();

  const groups = getMenuGroupsForRole(user?.role ?? null);

  return (
    <>
      {/* Backdrop mobile */}
      {mobileOpen ? (
        <button
          type="button"
          aria-label={t('topbar.toggleSidebar')}
          onClick={onMobileClose}
          className="fixed inset-0 z-30 bg-black/50 lg:hidden"
        />
      ) : null}

      <aside
        className={cn(
          'fixed inset-y-0 left-0 z-sidebar flex w-sidebar shrink-0 flex-col bg-sidebar text-white/90 shadow-none lg:static lg:translate-x-0',
          'transition-[width,transform] duration-[180ms] ease-in-out',
          collapsed ? 'lg:w-sidebar-collapsed' : 'lg:w-sidebar',
          mobileOpen ? 'translate-x-0' : '-translate-x-full',
        )}
        aria-label={t('app.shortName')}
      >
        {/* Brand */}
        <div
          className={cn(
            'flex h-topbar shrink-0 items-center gap-2 border-b border-white/10 px-3',
            collapsed && 'lg:justify-center lg:px-0',
          )}
        >
          <img
            src="/favicon.svg"
            alt=""
            className="h-6 w-6 shrink-0 rounded-[4px]"
            aria-hidden="true"
          />

          <div className={cn('min-w-0', collapsed && 'lg:hidden')}>
            <p className="truncate text-[12.5px] font-bold leading-tight text-white">
              {t('app.shortName')}
            </p>
            <p className="truncate text-[10px] leading-tight text-white/50">
              {t('topbar.brandSubtitle')}
            </p>
          </div>
        </div>

        {/* Navigasi */}
        <nav className="scrollbar-thin flex-1 overflow-y-auto overflow-x-hidden py-2">
          {groups.map((group) => (
            <div key={group.key} className="mb-2">
              {/* Label grup (disembunyikan saat collapsed) */}
              <p
                className={cn(
                  'mb-1 px-3 text-[10px] font-semibold uppercase tracking-[0.08em] text-white/40',
                  collapsed && 'lg:hidden',
                )}
              >
                {t(group.labelKey)}
              </p>

              {/* Divider saat collapsed */}
              {collapsed ? (
                <div className="mx-auto mb-1.5 h-px w-6 bg-white/10 lg:block" aria-hidden="true" />
              ) : null}

              <ul className="space-y-0.5 px-1.5">
                {group.items.map((item) => {
                  const Icon = item.icon;

                  return (
                    <li key={item.key}>
                      <NavLink
                        to={item.path}
                        onClick={onMobileClose}
                        title={collapsed ? t(item.labelKey) : undefined}
                        className={({ isActive }) =>
                          cn(
                            'group relative flex h-8 items-center gap-2 rounded-sm border-l-2 px-2 text-[12px] transition-colors duration-[120ms]',
                            collapsed && 'lg:justify-center lg:px-0',
                            isActive
                              ? 'border-accent bg-accent/20 font-medium text-white'
                              : 'border-transparent text-white/70 hover:bg-white/5 hover:text-white',
                          )
                        }
                      >
                        <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                        <span className={cn('truncate', collapsed && 'lg:hidden')}>
                          {t(item.labelKey)}
                        </span>
                      </NavLink>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </nav>

        {/* Footer sidebar */}
        <div className="shrink-0 border-t border-white/10 p-2">
          <button
            type="button"
            onClick={onOpenAbout}
            title={t('nav.items.about')}
            className={cn(
              'flex w-full items-center gap-2 rounded-sm px-2 py-1.5 text-[11px] text-white/60 transition-colors duration-[120ms] hover:bg-white/5 hover:text-white',
              collapsed && 'lg:justify-center lg:px-0',
            )}
          >
            <Info className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span className={cn('truncate', collapsed && 'lg:hidden')}>{t('nav.items.about')}</span>
          </button>

          <p
            className={cn(
              'px-2 pt-1 font-mono-num text-[10px] text-white/35',
              collapsed && 'lg:hidden',
            )}
          >
            {t('footer.version', { version: APP_META.version })} · {APP_META.build}
          </p>

          {collapsed ? (
            <PanelLeftClose className="mx-auto hidden h-3.5 w-3.5 text-white/30 lg:block" aria-hidden="true" />
          ) : null}
        </div>
      </aside>
    </>
  );
}
