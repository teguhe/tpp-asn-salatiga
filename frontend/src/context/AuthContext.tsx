import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';

import { APP_META } from '@/config/app';
import { api, ApiError } from '@/lib/api';
import { getStoredToken, mapBackendUser, storeToken } from '@/lib/auth';
import type { AuthError, AuthUser, BackendUser, GoogleLoginResponse } from '@/types/auth';

const MOCK_LOGOUT_KEY = 'tpp.mock.signed_out';

const MOCK_USER: AuthUser = {
  id: 1,
  uid: 'mock-super-admin',
  email: APP_META.developer.email,
  fullName: APP_META.developer.name,
  photoUrl: null,
  role: 'super_admin',
  unitId: null,
  unitName: 'Pemerintah Kota Salatiga',
  isActive: true,
};

const FIREBASE_CONFIG = {
  apiKey: import.meta.env.VITE_FIREBASE_API_KEY,
  authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
  projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID,
  storageBucket: import.meta.env.VITE_FIREBASE_STORAGE_BUCKET,
  messagingSenderId: import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID,
  appId: import.meta.env.VITE_FIREBASE_APP_ID,
};

interface AuthContextValue {
  user: AuthUser | null;
  isAuthenticated: boolean;
  isMockAuth: boolean;
  isInitializing: boolean;
  isMaintenanceMode: boolean;
  error: AuthError | null;
  pendingActivationEmail: string | null;
  signInWithGoogle: () => Promise<void>;
  signInAsMock: () => void;
  signOut: () => void;
  refreshUser: () => Promise<void>;
  clearError: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

/**
 * Provider autentikasi.
 * - Mode mock (`VITE_ENABLE_MOCK_AUTH !== 'false'`) untuk pengembangan lokal.
 * - Mode live: Firebase Google Sign-In → `POST /auth/google-login` → JWT.
 */
export function AuthProvider({ children }: { children: ReactNode }) {
  const isMockAuth = import.meta.env.VITE_ENABLE_MOCK_AUTH !== 'false';

  const [user, setUser] = useState<AuthUser | null>(null);
  const [isInitializing, setIsInitializing] = useState(true);
  const [isMaintenanceMode, setIsMaintenanceMode] = useState(false);
  const [error, setError] = useState<AuthError | null>(null);
  const [pendingActivationEmail, setPendingActivationEmail] = useState<string | null>(null);

  const fetchMaintenanceStatus = useCallback(async () => {
    try {
      const status = await api.get<{ maintenance_mode: boolean }>('/settings/maintenance');

      setIsMaintenanceMode(Boolean(status.maintenance_mode));
    } catch {
      setIsMaintenanceMode(false);
    }
  }, []);

  useEffect(() => {
    let active = true;

    const bootstrap = async () => {
      if (isMockAuth) {
        let signedOut = false;

        try {
          signedOut = window.sessionStorage.getItem(MOCK_LOGOUT_KEY) === 'true';
        } catch {
          signedOut = false;
        }

        if (active) {
          setUser(signedOut ? null : MOCK_USER);
          setIsInitializing(false);
        }

        return;
      }

      const token = getStoredToken();

      if (!token) {
        if (active) {
          setIsInitializing(false);
        }

        return;
      }

      try {
        const profile = await api.get<BackendUser>('/auth/me');

        if (active) {
          setUser(mapBackendUser(profile));
          void fetchMaintenanceStatus();
        }
      } catch {
        storeToken(null);

        if (active) {
          setUser(null);
        }
      } finally {
        if (active) {
          setIsInitializing(false);
        }
      }
    };

    void bootstrap();

    return () => {
      active = false;
    };
  }, [fetchMaintenanceStatus, isMockAuth]);

  const signInAsMock = useCallback(() => {
    try {
      window.sessionStorage.removeItem(MOCK_LOGOUT_KEY);
    } catch {
      /* abaikan. */
    }

    setError(null);
    setPendingActivationEmail(null);
    setUser(MOCK_USER);
  }, []);

  const signInWithGoogle = useCallback(async () => {
    setError(null);
    setPendingActivationEmail(null);

    if (isMockAuth) {
      signInAsMock();

      return;
    }

    if (!FIREBASE_CONFIG.apiKey || !FIREBASE_CONFIG.projectId) {
      setError({
        code: 'firebase_missing',
        message: 'Konfigurasi Firebase (VITE_FIREBASE_*) belum tersedia.',
      });

      return;
    }

    try {
      const { initializeApp, getApps } = await import('firebase/app');
      const { getAuth, GoogleAuthProvider, signInWithPopup } = await import('firebase/auth');

      const app = getApps()[0] ?? initializeApp(FIREBASE_CONFIG);
      const auth = getAuth(app);
      const provider = new GoogleAuthProvider();
      const credential = await signInWithPopup(auth, provider);
      const idToken = await credential.user.getIdToken();
      const response = await api.post<GoogleLoginResponse>('/auth/google-login', {
        id_token: idToken,
      });

      storeToken(response.access_token);
      setUser(mapBackendUser(response.user));
      await fetchMaintenanceStatus();
    } catch (caught) {
      if (caught instanceof ApiError) {
        if (caught.status === 403) {
          setError({ code: 'pending_activation', message: caught.message });
          setPendingActivationEmail(caught.message);

          return;
        }

        setError({ code: 'login_failed', message: caught.message });

        return;
      }

      setError({
        code: 'login_failed',
        message: caught instanceof Error ? caught.message : String(caught),
      });
    }
  }, [fetchMaintenanceStatus, isMockAuth, signInAsMock]);

  const signOut = useCallback(() => {
    storeToken(null);

    try {
      window.sessionStorage.setItem(MOCK_LOGOUT_KEY, 'true');
    } catch {
      /* abaikan. */
    }

    if (!isMockAuth) {
      void (async () => {
        try {
          const { getApps } = await import('firebase/app');
          const { getAuth, signOut: firebaseSignOut } = await import('firebase/auth');

          if (getApps().length > 0) {
            await firebaseSignOut(getAuth(getApps()[0]));
          }
        } catch {
          /* abaikan kegagalan sign-out Firebase. */
        }
      })();
    }

    setUser(null);
    setError(null);
    setPendingActivationEmail(null);
    setIsMaintenanceMode(false);
  }, [isMockAuth]);

  const refreshUser = useCallback(async () => {
    if (isMockAuth) {
      signInAsMock();

      return;
    }

    const token = getStoredToken();

    if (!token) {
      return;
    }

    try {
      const profile = await api.get<BackendUser>('/auth/me');

      setUser(mapBackendUser(profile));
      await fetchMaintenanceStatus();
    } catch {
      storeToken(null);
      setUser(null);
    }
  }, [fetchMaintenanceStatus, isMockAuth, signInAsMock]);

  const clearError = useCallback(() => setError(null), []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isAuthenticated: user !== null,
      isMockAuth,
      isInitializing,
      isMaintenanceMode,
      error,
      pendingActivationEmail,
      signInWithGoogle,
      signInAsMock,
      signOut,
      refreshUser,
      clearError,
    }),
    [
      clearError,
      error,
      isInitializing,
      isMaintenanceMode,
      isMockAuth,
      pendingActivationEmail,
      refreshUser,
      signInAsMock,
      signInWithGoogle,
      signOut,
      user,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error('useAuth harus dipakai di dalam <AuthProvider>.');
  }

  return context;
}
