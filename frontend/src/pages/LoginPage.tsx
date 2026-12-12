import { useMemo, useState } from 'react';

import { AlertCircle, ArrowRight, Loader2, LockKeyhole, ShieldCheck } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';

import { APP_META } from '@/config/app';
import { useAuth } from '@/context/AuthContext';
import { LanguageSwitcher } from '@/layout/LanguageSwitcher';
import { ThemeToggle } from '@/layout/ThemeToggle';

const ERROR_KEYS: Record<string, string> = {
  firebase_missing: 'auth.errors.firebaseMissing',
  login_failed: 'auth.errors.loginFailed',
  network: 'auth.errors.network',
};

function GoogleMark() {
  return (
    <svg viewBox="0 0 48 48" className="h-4 w-4" aria-hidden="true">
      <path
        fill="#EA4335"
        d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"
      />
      <path
        fill="#4285F4"
        d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"
      />
      <path
        fill="#FBBC05"
        d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"
      />
      <path
        fill="#34A853"
        d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"
      />
    </svg>
  );
}

/** Halaman Login Google (`prd.md` §2, design.md §6.7). */
export function LoginPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const location = useLocation();
  const { user, isAuthenticated, isMockAuth, error, signInWithGoogle, signInAsMock, clearError } =
    useAuth();

  const [busy, setBusy] = useState(false);

  const redirectTo = useMemo(() => {
    const state = location.state as { from?: string } | null;

    return state?.from && state.from !== '/login' ? state.from : '/dashboard';
  }, [location.state]);

  if (isAuthenticated && user?.isActive) {
    return <Navigate to={redirectTo} replace />;
  }

  const handleGoogle = async () => {
    setBusy(true);

    try {
      await signInWithGoogle();
      navigate(redirectTo, { replace: true });
    } finally {
      setBusy(false);
    }
  };

  const handleMock = () => {
    signInAsMock();
    navigate(redirectTo, { replace: true });
  };

  const errorMessage = error
    ? ERROR_KEYS[error.code]
      ? t(ERROR_KEYS[error.code])
      : error.message
    : null;

  return (
    <div className="flex min-h-screen bg-canvas text-content-primary">
      {/* Brand panel */}
      <aside
        className="relative hidden w-[46%] flex-col justify-between p-8 lg:flex"
        style={{
          background:
            'linear-gradient(160deg, var(--accent-primary) 0%, #07302f 100%)',
        }}
      >
        <div>
          <div className="flex items-center gap-2.5">
            <span className="grid h-9 w-9 place-items-center rounded-md bg-white/10 text-white">
              <ShieldCheck className="h-5 w-5" aria-hidden="true" />
            </span>
            <div>
              <p className="text-[15px] font-bold tracking-tight text-white">e-TPP ASN</p>
              <p className="text-[11px] text-white/70">Pemerintah Kota Salatiga</p>
            </div>
          </div>

          <h1 className="mt-10 max-w-md text-[26px] font-bold leading-snug text-white">
            {t('auth.heroTitle')}
          </h1>
          <p className="mt-2 max-w-md text-[12.5px] leading-relaxed text-white/75">
            {t('auth.heroSubtitle')}
          </p>

          <ul className="mt-6 space-y-1.5 text-[11.5px] text-white/70">
            {APP_META.regulations.slice(0, 3).map((regulation) => (
              <li key={regulation.code} className="flex gap-1.5">
                <span aria-hidden="true">•</span>
                <span>{regulation.code}</span>
              </li>
            ))}
          </ul>
        </div>

        <p className="text-[10.5px] text-white/55">
          {t('auth.credit', { name: APP_META.developer.name })} · v{APP_META.version}
        </p>
      </aside>

      {/* Form panel */}
      <main className="flex flex-1 items-center justify-center p-5">
        <div className="w-full max-w-[380px]">
          <div className="mb-4 flex items-center justify-end gap-1.5">
            <ThemeToggle />
            <LanguageSwitcher />
          </div>

          <div className="rounded-md border border-rule bg-surface p-5 shadow-[var(--shadow-sm)]">
            <div className="mb-4 flex items-center gap-2">
              <span
                className="grid h-9 w-9 place-items-center rounded-md"
                style={{ backgroundColor: 'var(--accent-subtle)', color: 'var(--accent-primary)' }}
              >
                <LockKeyhole className="h-4 w-4" aria-hidden="true" />
              </span>
              <div>
                <h2 className="text-panel-title text-content-primary">{t('auth.loginTitle')}</h2>
                <p className="text-[11px] text-content-muted">{t('auth.loginSubtitle')}</p>
              </div>
            </div>

            {errorMessage ? (
              <div
                role="alert"
                className="mb-3 flex items-start gap-1.5 rounded-sm border border-danger bg-danger-bg px-2.5 py-2 text-[11.5px] text-danger"
              >
                <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                <span>{errorMessage}</span>
              </div>
            ) : null}

            {error?.code === 'pending_activation' ? (
              <button
                type="button"
                className="btn mb-3 w-full"
                onClick={() => navigate('/pending', { replace: true })}
              >
                {t('auth.pending.openPage')}
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            ) : null}

            <button
              type="button"
              className="btn w-full justify-center gap-2 border-rule bg-surface py-2 text-[12.5px] font-medium hover:bg-surface-alt"
              onClick={() => {
                clearError();
                void handleGoogle();
              }}
              disabled={busy}
            >
              {busy ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <GoogleMark />
              )}
              {busy ? t('auth.signingIn') : t('auth.googleButton')}
            </button>

            {isMockAuth ? (
              <>
                <div className="my-3 flex items-center gap-2 text-[10.5px] uppercase tracking-[0.06em] text-content-muted">
                  <span className="h-px flex-1 bg-rule" aria-hidden="true" />
                  {t('auth.or')}
                  <span className="h-px flex-1 bg-rule" aria-hidden="true" />
                </div>
                <button
                  type="button"
                  className="btn w-full justify-center py-2 text-[12px]"
                  onClick={handleMock}
                >
                  {t('auth.mockButton')}
                </button>
                <p className="mt-2 text-center text-[10.5px] leading-relaxed text-content-muted">
                  {t('auth.mockHint')}
                </p>
              </>
            ) : null}
          </div>

          <p className="mt-4 flex items-center justify-center gap-1.5 text-center text-[10.5px] text-content-muted">
            <ShieldCheck className="h-3 w-3" aria-hidden="true" />
            {t('auth.secureNote')}
          </p>

          <p className="mt-3 text-center text-[10px] text-content-muted lg:hidden">
            {APP_META.regulations[0]?.code}
          </p>
        </div>
      </main>
    </div>
  );
}
