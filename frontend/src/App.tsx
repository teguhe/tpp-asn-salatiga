import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';

import { AuthProvider } from '@/context/AuthContext';
import { ThemeProvider } from '@/context/ThemeContext';
import { ToastProvider } from '@/context/ToastContext';
import { RequireAuth } from '@/components/auth/RequireAuth';
import { AppShell } from '@/layout';
import { DashboardPage } from '@/pages/DashboardPage';
import { ExportPage } from '@/pages/ExportPage';
import { FoundationPage } from '@/pages/FoundationPage';
import { LogAktivitasPage } from '@/pages/LogAktivitasPage';
import { LoginPage } from '@/pages/LoginPage';
import { MaintenancePage } from '@/pages/MaintenancePage';
import { MasterBesaranTppPage } from '@/pages/MasterBesaranTppPage';
import { MasterBulananPage } from '@/pages/MasterBulananPage';
import { MasterPphFinalPage } from '@/pages/MasterPphFinalPage';
import { MasterPtkpPage } from '@/pages/MasterPtkpPage';
import { MonitoringPage } from '@/pages/MonitoringPage';
import { PendingActivationPage } from '@/pages/PendingActivationPage';
import { PengajuanDetailPage } from '@/pages/PengajuanDetailPage';
import { PengajuanListPage } from '@/pages/PengajuanListPage';
import { PencairanPage } from '@/pages/PencairanPage';
import { PlaceholderPage } from '@/pages/PlaceholderPage';
import { SettingPage } from '@/pages/SettingPage';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      retry: 1,
      staleTime: 30_000,
    },
  },
});

/**
 * Root aplikasi: provider global (React Query, Tema, Auth, Toast) dan
 * router App Shell. Rute fungsional ditambahkan bertahap sesuai phase.
 */
export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <AuthProvider>
          <ToastProvider>
            <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
              <Routes>
                <Route path="/login" element={<LoginPage />} />
                <Route path="/pending" element={<PendingActivationPage />} />
                <Route path="/maintenance" element={<MaintenancePage />} />
                <Route element={<RequireAuth />}>
                  <Route path="/" element={<AppShell />}>
                    <Route index element={<Navigate to="/dashboard" replace />} />
                    <Route path="dashboard" element={<DashboardPage />} />
                    <Route path="status" element={<FoundationPage />} />
                    <Route path="master/besaran-tpp" element={<MasterBesaranTppPage />} />
                    <Route path="master/bulanan" element={<MasterBulananPage />} />
                    <Route path="master/ptkp" element={<MasterPtkpPage />} />
                    <Route path="master/khusus-pph-final" element={<MasterPphFinalPage />} />
                    <Route path="proses/generate" element={<PengajuanListPage />} />
                    <Route path="proses/pengajuan" element={<PengajuanListPage />} />
                    <Route path="proses/pengajuan/:masterId" element={<PengajuanDetailPage />} />
                    <Route path="proses/pencairan" element={<PencairanPage />} />
                    <Route path="monitoring" element={<MonitoringPage />} />
                    <Route path="monitoring/log-aktivitas" element={<LogAktivitasPage />} />
                    <Route path="export" element={<ExportPage />} />
                    <Route path="setting" element={<SettingPage />} />
                    <Route path="*" element={<PlaceholderPage />} />
                  </Route>
                </Route>
              </Routes>
            </BrowserRouter>
          </ToastProvider>
        </AuthProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}
