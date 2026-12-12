import { useCallback, useEffect, useState } from 'react';

import { Outlet, useLocation } from 'react-router-dom';

import { AboutAppModal } from '@/components/ui/AboutAppModal';

import { Sidebar } from './Sidebar';
import { TopUtilityBar } from './TopUtilityBar';

const SIDEBAR_STORAGE_KEY = 'sidebar_collapsed';

function getCurrentPeriod(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, '0');

  return `${String(now.getFullYear())}-${month}`;
}

/**
 * Kerangka aplikasi (App Shell).
 * Menggabungkan Sidebar collapsible, Top Utility Bar, area kerja, dan
 * modal global (About App). Seluruh halaman dirender lewat <Outlet />.
 */
export function AppShell() {
  const location = useLocation();

  const [collapsed, setCollapsed] = useState<boolean>(() => {
    try {
      return window.localStorage.getItem(SIDEBAR_STORAGE_KEY) === 'true';
    } catch {
      return false;
    }
  });

  const [mobileOpen, setMobileOpen] = useState(false);
  const [aboutOpen, setAboutOpen] = useState(false);

  // Persist state sidebar (design.md §5.3).
  useEffect(() => {
    try {
      window.localStorage.setItem(SIDEBAR_STORAGE_KEY, String(collapsed));
    } catch {
      /* localStorage tidak tersedia — abaikan. */
    }
  }, [collapsed]);

  // Tutup drawer setiap kali rute berubah.
  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  const toggleCollapse = useCallback(() => setCollapsed((previous) => !previous), []);
  const openMobile = useCallback(() => setMobileOpen(true), []);
  const closeMobile = useCallback(() => setMobileOpen(false), []);
  const openAbout = useCallback(() => setAboutOpen(true), []);
  const closeAbout = useCallback(() => setAboutOpen(false), []);

  return (
    <div className="flex min-h-screen w-full bg-canvas">
      <Sidebar
        collapsed={collapsed}
        mobileOpen={mobileOpen}
        onMobileClose={closeMobile}
        onOpenAbout={openAbout}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <TopUtilityBar
          collapsed={collapsed}
          onToggleCollapse={toggleCollapse}
          onOpenMobile={openMobile}
          onOpenAbout={openAbout}
          period={getCurrentPeriod()}
        />

        <main className="app-workspace print-area">
          <Outlet />
        </main>
      </div>

      <AboutAppModal open={aboutOpen} onClose={closeAbout} />
    </div>
  );
}
