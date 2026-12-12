import { Wrench } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { Navigate, useNavigate } from 'react-router-dom';

import { APP_META } from '@/config/app';
import { useAuth } from '@/context/AuthContext';

/** Halaman Maintenance Mode untuk pengguna non-Super Admin. */
export function MaintenancePage() {
  const { t } = useTranslation();
  const { user, isMaintenanceMode, signOut, refreshUser } = useAuth();
  const navigate = useNavigate();

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (!isMaintenanceMode && user.role !== 'super_admin') {
    return <Navigate to="/dashboard" replace />;
  }

  const handleRetry = async () => {
    await refreshUser();

    if (!isMaintenanceMode) {
      navigate('/dashboard', { replace: true });
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-canvas p-5">
      <div className="w-full max-w-[440px] rounded-md border border-rule bg-surface p-6">
        <div className="flex items-center gap-2">
          <span
            className="grid h-10 w-10 place-items-center rounded-md"
            style={{ backgroundColor: 'var(--color-warning-bg)', color: 'var(--color-warning)' }}
          >
            <Wrench className="h-5 w-5" aria-hidden="true" />
          </span>
          <div>
            <h1 className="text-panel-title text-content-primary">
              {t('auth.maintenance.title')}
            </h1>
            <p className="text-[11px] text-content-muted">{APP_META.name}</p>
          </div>
        </div>

        <p className="mt-3 text-[12.5px] leading-relaxed text-content-secondary">
          {t('auth.maintenance.message')}
        </p>

        {user.role === 'super_admin' ? (
          <p className="mt-2 rounded-sm border border-info bg-info-bg px-2.5 py-1.5 text-[11.5px] text-info">
            {t('auth.maintenance.superNote')}
          </p>
        ) : null}

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <button type="button" className="btn btn-primary" onClick={() => void handleRetry()}>
            {t('auth.maintenance.retry')}
          </button>
          {user.role === 'super_admin' ? (
            <button type="button" className="btn" onClick={() => navigate('/dashboard')}>
              {t('auth.maintenance.openDashboard')}
            </button>
          ) : null}
          <button
            type="button"
            className="btn"
            onClick={() => {
              signOut();
              navigate('/login', { replace: true });
            }}
          >
            {t('auth.signOut')}
          </button>
        </div>
      </div>
    </div>
  );
}
