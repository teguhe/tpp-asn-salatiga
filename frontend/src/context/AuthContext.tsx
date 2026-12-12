import { createContext, useCallback, useContext, useMemo, type ReactNode } from 'react';

import { APP_META } from '@/config/app';
import type { AuthUser } from '@/types/auth';

/**
 * Phase 1 memakai autentikasi MOCK agar App Shell dapat diuji tanpa
 * Firebase. Phase 3 akan menggantinya dengan verifikasi Firebase
 * (`/auth/google-login`) + middleware RBAC.
 */
const MOCK_USER: AuthUser = {
  uid: 'mock-super-admin',
  email: APP_META.developer.email,
  fullName: APP_META.developer.name,
  photoUrl: null,
  role: 'super_admin',
  unitId: 1,
  unitName: 'Pemerintah Kota Salatiga',
  isActive: true,
};

interface AuthContextValue {
  user: AuthUser | null;
  isAuthenticated: boolean;
  isMockAuth: boolean;
  signOut: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const user = MOCK_USER;
  const isMockAuth = import.meta.env.VITE_ENABLE_MOCK_AUTH !== 'false';

  const signOut = useCallback(() => {
    // TODO(Phase 3): panggil firebase signOut + hapus sesi server.
    console.info('[e-TPP] Sign out dipanggil — autentikasi Firebase aktif pada Phase 3.');
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isAuthenticated: user !== null,
      isMockAuth,
      signOut,
    }),
    [user, isMockAuth, signOut],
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
