import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { useAuth } from '@/context/AuthContext';

/**
 * Guard rute terproteksi: wajib login, akun aktif, dan (kecuali
 * Super Admin) aplikasi tidak dalam Maintenance Mode.
 */
export function RequireAuth() {
  const { t } = useTranslation();
  const { user, isInitializing, isMaintenanceMode } = useAuth();
  const location = useLocation();

  if (isInitializing) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-canvas">
        <div className="flex flex-col items-center gap-2">
          <Loader2 className="h-6 w-6 animate-spin" style={{ color: 'var(--accent-primary)' }} />
          <p className="text-[12px] text-content-muted">{t('auth.initializing')}</p>
        </div>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }

  if (!user.isActive) {
    return <Navigate to="/pending" replace />;
  }

  if (isMaintenanceMode && user.role !== 'super_admin') {
    return <Navigate to="/maintenance" replace />;
  }

  return <Outlet />;
}
