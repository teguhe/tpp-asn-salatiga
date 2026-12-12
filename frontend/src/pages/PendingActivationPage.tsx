import { useState } from 'react';

import { Clock3, LogOut, RefreshCw } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { Navigate, useNavigate } from 'react-router-dom';

import { APP_META } from '@/config/app';
import { useAuth } from '@/context/AuthContext';
import { useToast } from '@/context/ToastContext';

/** Halaman akun menunggu aktivasi (is_active = false). */
export function PendingActivationPage() {
  const { t } = useTranslation();
  const { user, refreshUser, signOut } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();
  const [checking, setChecking] = useState(false);

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (user.isActive) {
    return <Navigate to="/dashboard" replace />;
  }

  const handleCheck = async () => {
    setChecking(true);

    try {
      await refreshUser();
      toast({ variant: 'info', title: t('auth.pending.checking') });
    } finally {
      setChecking(false);
    }
  };

  const handleSignOut = () => {
    signOut();
    navigate('/login', { replace: true });
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-canvas p-5">
      <div className="w-full max-w-[430px] rounded-md border border-rule bg-surface p-6">
        <div className="flex items-center gap-2">
          <span
            className="grid h-10 w-10 place-items-center rounded-md"
            style={{ backgroundColor: 'var(--color-warning-bg)', color: 'var(--color-warning)' }}
          >
            <Clock3 className="h-5 w-5" aria-hidden="true" />
          </span>
          <div>
            <h1 className="text-panel-title text-content-primary">{t('auth.pending.title')}</h1>
            <p className="text-[11px] text-content-muted">{APP_META.shortName}</p>
          </div>
        </div>

        <p className="mt-3 text-[12.5px] leading-relaxed text-content-secondary">
          {t('auth.pending.message')}
        </p>

        <div className="mt-3 rounded-sm border border-rule bg-surface-alt/60 px-2.5 py-2">
          <p className="text-[10.5px] uppercase tracking-[0.05em] text-content-muted">
            {t('auth.pending.emailLabel')}
          </p>
          <p className="font-mono-num text-[12px] text-content-primary">{user.email}</p>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => void handleCheck()}
            disabled={checking}
          >
            <RefreshCw
              className={checking ? 'h-3.5 w-3.5 animate-spin' : 'h-3.5 w-3.5'}
              aria-hidden="true"
            />
            {checking ? t('auth.pending.checking') : t('auth.pending.check')}
          </button>
          <button type="button" className="btn" onClick={handleSignOut}>
            <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
            {t('auth.signOut')}
          </button>
        </div>

        <p className="mt-4 text-[10.5px] leading-relaxed text-content-muted">
          {t('auth.pending.hint')}
        </p>
      </div>
    </div>
  );
}
