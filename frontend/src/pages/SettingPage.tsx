import { useEffect, useMemo, useState } from 'react';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import { Archive, Bell, Database, KeyRound, RefreshCw, Save, Users, UserCog } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { ApiKeyTab } from '@/components/setting/ApiKeyTab';
import { ParameterTab } from '@/components/setting/ParameterTab';
import { UsersTab } from '@/components/setting/UsersTab';
import { CompactDataGrid, LedgerPanel } from '@/components/ledger';
import { Badge } from '@/components/ui/Badge';
import { Modal } from '@/components/ui/Modal';
import { useAuth } from '@/context/AuthContext';
import { useToast } from '@/context/ToastContext';
import { api, ApiError, buildQueryString } from '@/lib/api';
import { formatDateTime } from '@/lib/format';
import { cn } from '@/lib/utils';
import type { PaginatedResponse } from '@/types/tpp-besaran';
import type {
  BackupCreated,
  BackupLogRow,
  MaintenanceStatus,
  MaxPeriodStatus,
  SettingTab,
  TelegramConfig,
} from '@/types/setting';

const SUPER = new Set(['super_admin']);
const ADMIN_PANEL = new Set(['super_admin', 'admin_utama']);
const API_READ = new Set(['super_admin', 'admin_utama', 'admin_kota', 'audit']);

function formatBytes(value: number | null): string {
  if (!value) {
    return '-';
  }

  if (value < 1024) {
    return `${value} B`;
  }

  if (value < 1024 * 1024) {
    return `${(value / 1024).toFixed(1)} KB`;
  }

  return `${(value / (1024 * 1024)).toFixed(2)} MB`;
}

/** Halaman Setting (`prd.md` §5.7 / design.md §6.6). */
export function SettingPage() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const role = user?.role ?? 'audit';
  const isSuper = SUPER.has(role);
  const isAdminPanel = ADMIN_PANEL.has(role);
  const canApiRead = API_READ.has(role);

  const [tab, setTab] = useState<SettingTab>('umum');

  const [maxPeriodInput, setMaxPeriodInput] = useState('');
  const [maintenanceInput, setMaintenanceInput] = useState(false);
  const [telegramInput, setTelegramInput] = useState({
    enabled: false,
    chat_id: '',
    bot_token: '',
  });
  const [testMessage, setTestMessage] = useState('Uji coba notifikasi e-TPP ASN Salatiga.');
  const [backupLabel, setBackupLabel] = useState('');
  const [backupResult, setBackupResult] = useState<BackupCreated | null>(null);
  const [restoreOpen, setRestoreOpen] = useState(false);
  const [restoreFilename, setRestoreFilename] = useState('');
  const [restoreConfirm, setRestoreConfirm] = useState('');

  const maxPeriodQuery = useQuery({
    queryKey: ['settings-max-period'],
    queryFn: () => api.get<MaxPeriodStatus>('/settings/max-period'),
    enabled: isAdminPanel || canApiRead,
  });

  const maintenanceQuery = useQuery({
    queryKey: ['settings-maintenance'],
    queryFn: () => api.get<MaintenanceStatus>('/settings/maintenance'),
    enabled: isAdminPanel,
  });

  const telegramQuery = useQuery({
    queryKey: ['settings-telegram'],
    queryFn: () => api.get<TelegramConfig>('/settings/telegram'),
    enabled: isSuper && tab === 'telegram',
  });

  const backupHistoryQuery = useQuery({
    queryKey: ['settings-backup-history'],
    queryFn: () =>
      api.get<PaginatedResponse<BackupLogRow>>(
        `/settings/backup/history${buildQueryString({ page: 1, page_size: 25 })}`,
      ),
    enabled: isAdminPanel && tab === 'backup',
  });

  useEffect(() => {
    if (maxPeriodQuery.data && !maxPeriodInput) {
      setMaxPeriodInput(maxPeriodQuery.data.max_period);
    }
  }, [maxPeriodInput, maxPeriodQuery.data]);

  useEffect(() => {
    if (maintenanceQuery.data) {
      setMaintenanceInput(maintenanceQuery.data.maintenance_mode);
    }
  }, [maintenanceQuery.data]);

  useEffect(() => {
    if (telegramQuery.data) {
      setTelegramInput({
        enabled: telegramQuery.data.enabled,
        chat_id: telegramQuery.data.chat_id ?? '',
        bot_token: '',
      });
    }
  }, [telegramQuery.data]);

  const handleError = (error: unknown) => {
    toast({
      variant: 'error',
      title: t('toast.error'),
      description: error instanceof ApiError ? error.message : String(error),
    });
  };

  const maxPeriodMutation = useMutation({
    mutationFn: () => api.put<MaxPeriodStatus>('/settings/max-period', {
      max_period: maxPeriodInput,
    }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['settings-max-period'] });
      void queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      toast({ variant: 'success', title: t('setting.umum.saved') });
    },
    onError: handleError,
  });

  const maintenanceMutation = useMutation({
    mutationFn: () =>
      api.put<MaintenanceStatus>('/settings/maintenance', {
        maintenance_mode: maintenanceInput,
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['settings-maintenance'] });
      toast({ variant: 'success', title: t('setting.umum.saved') });
    },
    onError: handleError,
  });

  const telegramMutation = useMutation({
    mutationFn: () =>
      api.put<TelegramConfig>('/settings/telegram', {
        enabled: telegramInput.enabled,
        chat_id: telegramInput.chat_id.trim() || null,
        bot_token: telegramInput.bot_token.trim() || undefined,
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['settings-telegram'] });
      toast({ variant: 'success', title: t('setting.telegram.saved') });
    },
    onError: handleError,
  });

  const telegramTestMutation = useMutation({
    mutationFn: () =>
      api.post<{ sent: boolean; message: string }>('/settings/telegram/test', {
        message: testMessage,
      }),
    onSuccess: () => toast({ variant: 'success', title: t('setting.telegram.testSent') }),
    onError: handleError,
  });

  const backupMutation = useMutation({
    mutationFn: () =>
      api.post<BackupCreated>('/settings/backup', {
        label: backupLabel.trim() || null,
      }),
    onSuccess: (result) => {
      setBackupResult(result);
      void queryClient.invalidateQueries({ queryKey: ['settings-backup-history'] });
      toast({ variant: 'success', title: t('setting.backup.created') });
    },
    onError: handleError,
  });

  const restoreMutation = useMutation({
    mutationFn: () =>
      api.post<{ message: string }>('/settings/restore', {
        filename: restoreFilename.trim(),
        confirmation: restoreConfirm.trim().toUpperCase(),
      }),
    onSuccess: () => {
      setRestoreOpen(false);
      setRestoreFilename('');
      setRestoreConfirm('');
      void queryClient.invalidateQueries({ queryKey: ['settings-backup-history'] });
      toast({ variant: 'success', title: t('setting.backup.restored') });
    },
    onError: handleError,
  });

  const tabs = useMemo(() => {
    const items: Array<{ key: SettingTab; label: string; icon: typeof Bell }> = [
      { key: 'umum', label: t('setting.tabs.umum'), icon: UserCog },
    ];

    if (isSuper) {
      items.push({ key: 'telegram', label: t('setting.tabs.telegram'), icon: Bell });
    }

    if (isAdminPanel) {
      items.push({ key: 'parameter', label: t('setting.tabs.parameter'), icon: Archive });
      items.push({ key: 'pengguna', label: t('setting.tabs.pengguna'), icon: Users });
    }

    if (canApiRead) {
      items.push({ key: 'api-key', label: t('setting.tabs.apiKey'), icon: KeyRound });
    }

    if (isAdminPanel) {
      items.push({ key: 'backup', label: t('setting.tabs.backup'), icon: Database });
    }

    return items;
  }, [canApiRead, isAdminPanel, isSuper, t]);

  const backupColumns = useMemo<ColumnDef<BackupLogRow>[]>(
    () => [
      {
        id: 'filename',
        header: () => t('setting.backup.columns.filename'),
        size: 300,
        cell: ({ row }) => (
          <span className="font-mono-num text-[11px]">{row.original.filename}</span>
        ),
      },
      {
        id: 'size',
        header: () => t('setting.backup.columns.size'),
        size: 100,
        cell: ({ row }) => (
          <span className="font-mono-num">{formatBytes(row.original.file_size_bytes)}</span>
        ),
      },
      {
        id: 'type',
        header: () => t('setting.backup.columns.type'),
        size: 100,
        cell: ({ row }) => (
          <Badge variant={row.original.action_type === 'RESTORE' ? 'warning' : 'info'}>
            {row.original.action_type ?? '-'}
          </Badge>
        ),
      },
      {
        id: 'status',
        header: () => t('setting.backup.columns.status'),
        size: 100,
        cell: ({ row }) => (
          <Badge variant={row.original.status === 'SUCCESS' ? 'success' : 'danger'}>
            {row.original.status}
          </Badge>
        ),
      },
      {
        id: 'created_at',
        header: () => t('setting.backup.columns.created'),
        size: 140,
        cell: ({ row }) => (
          <span className="font-mono-num text-[11px]">
            {formatDateTime(row.original.created_at)}
          </span>
        ),
      },
    ],
    [t],
  );

  if (!isAdminPanel && !canApiRead) {
    return (
      <div className="flex min-h-[40vh] items-center justify-center">
        <p className="text-[12.5px] text-content-secondary">{t('setting.noAccess')}</p>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div>
        <h1 className="text-page-title text-content-primary">{t('setting.title')}</h1>
        <p className="mt-0.5 max-w-3xl text-[12px] leading-relaxed text-content-secondary">
          {t('setting.description')}
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-1 border-b border-rule" role="tablist">
        {tabs.map((item) => {
          const Icon = item.icon;
          const active = tab === item.key;

          return (
            <button
              key={item.key}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setTab(item.key)}
              className={cn(
                '-mb-px flex items-center gap-1.5 border-b-2 px-2.5 py-1.5 text-[12px] font-medium transition-colors duration-[120ms]',
                active
                  ? 'border-accent text-accent'
                  : 'border-transparent text-content-muted hover:text-content-primary',
              )}
            >
              <Icon className="h-3.5 w-3.5" aria-hidden="true" />
              {item.label}
            </button>
          );
        })}
      </div>

      {tab === 'umum' ? (
        <div className="space-y-3">
          <LedgerPanel
            title={t('setting.umum.title')}
            description={t('setting.umum.description')}
            actions={
              <Badge variant="neutral">{t(`role.${role}`)}</Badge>
            }
            bodyClassName="p-3"
          >
            <div className="grid gap-3 md:grid-cols-2">
              <div className="rounded-sm border border-rule bg-surface-alt/40 p-2.5">
                <label className="block">
                  <span className="label">{t('setting.umum.maxPeriod')}</span>
                  <input
                    type="month"
                    value={maxPeriodInput}
                    onChange={(event) => setMaxPeriodInput(event.target.value)}
                    className="input h-[30px] w-[160px] font-mono-num"
                    disabled={!isSuper}
                    readOnly={!isSuper}
                  />
                </label>
                <p className="mt-1 text-[11px] text-content-muted">
                  {t('setting.umum.maxPeriodHint')}
                </p>
                {isSuper ? (
                  <button
                    type="button"
                    className="btn mt-2"
                    onClick={() => maxPeriodMutation.mutate()}
                    disabled={maxPeriodMutation.isPending || !maxPeriodInput}
                  >
                    <Save className="h-3.5 w-3.5" aria-hidden="true" />
                    {t('setting.umum.save')}
                  </button>
                ) : (
                  <Badge variant="neutral">{t('setting.umum.readonly')}</Badge>
                )}
              </div>

              <div className="rounded-sm border border-rule bg-surface-alt/40 p-2.5">
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={maintenanceInput}
                    onChange={(event) => setMaintenanceInput(event.target.checked)}
                    disabled={!isAdminPanel}
                    className="h-3.5 w-3.5"
                  />
                  <span className="text-[12px] font-medium text-content-primary">
                    {t('setting.umum.maintenance')}
                  </span>
                  <Badge variant={maintenanceInput ? 'danger' : 'success'} dot>
                    {maintenanceInput
                      ? t('setting.umum.maintenanceOn')
                      : t('setting.umum.maintenanceOff')}
                  </Badge>
                </label>
                <p className="mt-1 text-[11px] text-content-muted">
                  {t('setting.umum.maintenanceHint')}
                </p>
                {maintenanceQuery.data?.updated_at ? (
                  <p className="mt-1 font-mono-num text-[10.5px] text-content-muted">
                    {t('setting.umum.updatedAt')}: {formatDateTime(maintenanceQuery.data.updated_at)}
                  </p>
                ) : null}
                {isAdminPanel ? (
                  <button
                    type="button"
                    className="btn mt-2"
                    onClick={() => maintenanceMutation.mutate()}
                    disabled={maintenanceMutation.isPending}
                  >
                    <Save className="h-3.5 w-3.5" aria-hidden="true" />
                    {t('setting.umum.save')}
                  </button>
                ) : null}
              </div>
            </div>
          </LedgerPanel>
        </div>
      ) : null}

      {tab === 'telegram' && isSuper ? (
        <LedgerPanel
          title={t('setting.telegram.title')}
          description={t('setting.telegram.description')}
          actions={
            <Badge variant={telegramQuery.data?.enabled ? 'success' : 'neutral'} dot>
              {telegramQuery.data?.enabled
                ? t('setting.telegram.enabledBadge')
                : t('setting.telegram.disabledBadge')}
            </Badge>
          }
          bodyClassName="p-3"
        >
          <div className="grid gap-2 md:grid-cols-2">
            <label className="flex items-center gap-2 md:col-span-2">
              <input
                type="checkbox"
                checked={telegramInput.enabled}
                onChange={(event) =>
                  setTelegramInput({ ...telegramInput, enabled: event.target.checked })
                }
                className="h-3.5 w-3.5"
              />
              <span className="text-[12px] text-content-primary">
                {t('setting.telegram.enabled')}
              </span>
            </label>
            <label className="block">
              <span className="label">{t('setting.telegram.chatId')}</span>
              <input
                value={telegramInput.chat_id}
                onChange={(event) =>
                  setTelegramInput({ ...telegramInput, chat_id: event.target.value })
                }
                className="input font-mono-num"
                placeholder="-1001234567890"
              />
            </label>
            <label className="block">
              <span className="label">{t('setting.telegram.botToken')}</span>
              <input
                type="password"
                value={telegramInput.bot_token}
                onChange={(event) =>
                  setTelegramInput({ ...telegramInput, bot_token: event.target.value })
                }
                className="input font-mono-num"
                placeholder={telegramQuery.data?.bot_token_masked ?? ''}
              />
            </label>
            <p className="text-[11px] text-content-muted md:col-span-2">
              {t('setting.telegram.botTokenHint')}
            </p>
            <div className="md:col-span-2 flex flex-wrap items-center gap-2">
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => telegramMutation.mutate()}
                disabled={telegramMutation.isPending}
              >
                <Save className="h-3.5 w-3.5" aria-hidden="true" />
                {t('setting.telegram.save')}
              </button>
              <input
                value={testMessage}
                onChange={(event) => setTestMessage(event.target.value)}
                className="input h-[30px] flex-1 text-[11.5px]"
                aria-label={t('setting.telegram.testMessage')}
              />
              <button
                type="button"
                className="btn"
                onClick={() => telegramTestMutation.mutate()}
                disabled={telegramTestMutation.isPending || !testMessage.trim()}
              >
                <Bell className="h-3.5 w-3.5" aria-hidden="true" />
                {t('setting.telegram.testSend')}
              </button>
            </div>
          </div>
        </LedgerPanel>
      ) : null}

      {tab === 'parameter' && isAdminPanel ? <ParameterTab /> : null}
      {tab === 'pengguna' && isAdminPanel ? <UsersTab /> : null}
      {tab === 'api-key' && canApiRead ? <ApiKeyTab canManage={isAdminPanel} /> : null}

      {tab === 'backup' && isAdminPanel ? (
        <div className="space-y-3">
          <LedgerPanel
            title={t('setting.backup.title')}
            description={t('setting.backup.description')}
            actions={<Badge variant="warning">{t('setting.backup.encryption')}</Badge>}
            bodyClassName="p-3"
          >
            <div className="flex flex-wrap items-end gap-2">
              <label className="block">
                <span className="label">{t('setting.backup.label')}</span>
                <input
                  value={backupLabel}
                  onChange={(event) => setBackupLabel(event.target.value)}
                  className="input h-[30px] w-[220px]"
                  placeholder={t('setting.backup.labelPlaceholder')}
                />
              </label>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => backupMutation.mutate()}
                disabled={backupMutation.isPending}
              >
                <Database className="h-3.5 w-3.5" aria-hidden="true" />
                {t('setting.backup.create')}
              </button>
              <button
                type="button"
                className="btn btn-danger"
                onClick={() => setRestoreOpen(true)}
              >
                <Archive className="h-3.5 w-3.5" aria-hidden="true" />
                {t('setting.backup.restoreButton')}
              </button>
              <button
                type="button"
                className="btn"
                onClick={() => void backupHistoryQuery.refetch()}
                disabled={backupHistoryQuery.isFetching}
              >
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                {t('common.refresh')}
              </button>
            </div>

            {backupResult ? (
              <div className="mt-2.5 rounded-sm border border-success bg-success-bg/40 p-2.5">
                <p className="font-mono-num text-[11.5px] break-all">
                  {backupResult.filename}
                </p>
                <p className="mt-1 text-[11px] text-content-secondary">
                  {t('setting.backup.resultMeta', {
                    size: formatBytes(backupResult.size_bytes),
                    algo: backupResult.encryption_algo,
                  })}
                </p>
                <p className="mt-0.5 break-all font-mono-num text-[10px] text-content-muted">
                  SHA-256: {backupResult.checksum_sha256}
                </p>
              </div>
            ) : null}
          </LedgerPanel>

          <LedgerPanel
            title={t('setting.backup.historyTitle')}
            description={t('setting.backup.historyDescription')}
            bodyClassName="p-0"
          >
            <CompactDataGrid<BackupLogRow>
              data={backupHistoryQuery.data?.items ?? []}
              columns={backupColumns}
              getRowId={(row) => String(row.id)}
              initialPageSize={10}
              emptyMessage={t('setting.backup.empty')}
            />
          </LedgerPanel>
        </div>
      ) : null}

      {/* Modal Restore destruktif */}
      <Modal
        open={restoreOpen}
        onClose={() => setRestoreOpen(false)}
        title={t('setting.backup.restoreTitle')}
        size="md"
        footer={
          <>
            <button type="button" className="btn" onClick={() => setRestoreOpen(false)}>
              {t('common.cancel')}
            </button>
            <button
              type="button"
              className="btn btn-danger"
              onClick={() => restoreMutation.mutate()}
              disabled={
                restoreMutation.isPending ||
                !/^[A-Za-z0-9._-]+\.zip\.enc$/.test(restoreFilename.trim()) ||
                restoreConfirm.trim().toUpperCase() !== 'RESTORE'
              }
            >
              {t('setting.backup.restoreConfirm')}
            </button>
          </>
        }
      >
        <div className="space-y-2.5">
          <p className="rounded-sm border border-danger bg-danger-bg px-2.5 py-1.5 text-[11.5px] text-danger">
            {t('setting.backup.restoreWarning')}
          </p>
          <label className="block">
            <span className="label">{t('setting.backup.restoreFilename')}</span>
            <input
              value={restoreFilename}
              onChange={(event) => setRestoreFilename(event.target.value)}
              className="input font-mono-num"
              placeholder="backup_20261212_235900.zip.enc"
            />
          </label>
          <label className="block">
            <span className="label">{t('setting.backup.restoreConfirmation')}</span>
            <input
              value={restoreConfirm}
              onChange={(event) => setRestoreConfirm(event.target.value)}
              className="input font-mono-num"
              placeholder="RESTORE"
            />
          </label>
        </div>
      </Modal>
    </div>
  );
}
