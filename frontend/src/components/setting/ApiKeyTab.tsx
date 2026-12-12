import { useMemo, useState } from 'react';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import { Copy, KeyRound, RefreshCw, ShieldOff } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import {
  CompactDataGrid,
  DockedToolbar,
  DockedToolbarButton,
  LedgerPanel,
} from '@/components/ledger';
import { Badge } from '@/components/ui/Badge';
import { DestructiveConfirmModal } from '@/components/ui/DestructiveConfirmModal';
import { Modal } from '@/components/ui/Modal';
import { useToast } from '@/context/ToastContext';
import { api, ApiError, buildQueryString } from '@/lib/api';
import { formatDateTime } from '@/lib/format';
import { cn } from '@/lib/utils';
import type { PaginatedResponse } from '@/types/tpp-besaran';
import type {
  ApiAccessLogRow,
  ApiKeyCreatePayload,
  ApiKeyCreated,
  ApiKeyRow,
} from '@/types/setting';

const SCOPES = ['tpp:read', 'pencairan:read'] as const;

interface CreateForm {
  owner_email: string;
  label: string;
  scopes: string[];
  expires_at: string;
}

function defaultExpiry(): string {
  const date = new Date();
  date.setFullYear(date.getFullYear() + 1);

  return date.toISOString().slice(0, 16);
}

/** Tab Manajemen API Key Outbound + log akses. */
export function ApiKeyTab({ canManage = true }: { canManage?: boolean }) {
  const { t } = useTranslation();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const [ownerFilter, setOwnerFilter] = useState('');
  const [activeFilter, setActiveFilter] = useState('');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);

  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState<CreateForm>({
    owner_email: '',
    label: '',
    scopes: [...SCOPES],
    expires_at: defaultExpiry(),
  });
  const [created, setCreated] = useState<ApiKeyCreated | null>(null);
  const [revokeTarget, setRevokeTarget] = useState<ApiKeyRow | null>(null);

  const keysQuery = useQuery({
    queryKey: ['api-keys', ownerFilter, activeFilter, page, pageSize],
    queryFn: () =>
      api.get<PaginatedResponse<ApiKeyRow>>(
        `/api-keys${buildQueryString({
          page,
          page_size: pageSize,
          owner_email: ownerFilter || undefined,
          is_active: activeFilter === '' ? undefined : activeFilter === 'active',
        })}`,
      ),
    placeholderData: (previousData) => previousData,
  });

  const logsQuery = useQuery({
    queryKey: ['api-access-logs'],
    queryFn: () =>
      api.get<PaginatedResponse<ApiAccessLogRow>>(
        `/api-keys/logs${buildQueryString({ page: 1, page_size: 15 })}`,
      ),
  });

  const rows = useMemo(() => keysQuery.data?.items ?? [], [keysQuery.data]);
  const meta = keysQuery.data?.meta;
  const logs = useMemo(() => logsQuery.data?.items ?? [], [logsQuery.data]);

  const handleError = (error: unknown) => {
    toast({
      variant: 'error',
      title: t('toast.error'),
      description: error instanceof ApiError ? error.message : String(error),
    });
  };

  const createMutation = useMutation({
    mutationFn: () => {
      const payload: ApiKeyCreatePayload = {
        owner_email: form.owner_email.trim().toLowerCase(),
        label: form.label.trim(),
        scopes: form.scopes,
        expires_at: new Date(form.expires_at).toISOString(),
      };

      return api.post<ApiKeyCreated>('/api-keys', payload);
    },
    onSuccess: (result) => {
      setCreateOpen(false);
      setCreated(result);
      setForm({ owner_email: '', label: '', scopes: [...SCOPES], expires_at: defaultExpiry() });
      void queryClient.invalidateQueries({ queryKey: ['api-keys'] });
    },
    onError: handleError,
  });

  const revokeMutation = useMutation({
    mutationFn: (row: ApiKeyRow) => api.post<ApiKeyRow>(`/api-keys/${row.id}/revoke`, {}),
    onSuccess: () => {
      setRevokeTarget(null);
      void queryClient.invalidateQueries({ queryKey: ['api-keys'] });
      toast({ variant: 'success', title: t('setting.apiKey.revoked') });
    },
    onError: handleError,
  });

  const columns = useMemo<ColumnDef<ApiKeyRow>[]>(
    () => [
      {
        id: 'owner_email',
        header: () => t('setting.apiKey.columns.owner'),
        size: 210,
        cell: ({ row }) => (
          <span className="truncate text-[11.5px]">{row.original.owner_email}</span>
        ),
      },
      {
        id: 'label',
        header: () => t('setting.apiKey.columns.label'),
        size: 170,
        cell: ({ row }) => <span className="truncate">{row.original.label}</span>,
      },
      {
        id: 'key_prefix',
        header: () => t('setting.apiKey.columns.prefix'),
        size: 130,
        cell: ({ row }) => (
          <span className="font-mono-num text-[11px]">{row.original.key_prefix}…</span>
        ),
      },
      {
        id: 'scopes',
        header: () => t('setting.apiKey.columns.scopes'),
        size: 200,
        cell: ({ row }) => (
          <span className="flex flex-wrap gap-1">
            {(row.original.scopes ?? []).map((scope) => (
              <Badge key={scope} variant="info">
                {scope}
              </Badge>
            ))}
          </span>
        ),
      },
      {
        id: 'expires_at',
        header: () => t('setting.apiKey.columns.expires'),
        size: 130,
        cell: ({ row }) => (
          <span className="font-mono-num text-[11px]">
            {formatDateTime(row.original.expires_at)}
          </span>
        ),
      },
      {
        id: 'status',
        header: () => t('setting.apiKey.columns.status'),
        size: 110,
        cell: ({ row }) =>
          row.original.is_active ? (
            <Badge variant="success" dot>
              {t('setting.apiKey.active')}
            </Badge>
          ) : (
            <Badge variant="danger">{t('setting.apiKey.revokedBadge')}</Badge>
          ),
      },
      {
        id: 'aksi',
        header: () => <span className="sr-only">{t('common.actions')}</span>,
        size: 90,
        enableSorting: false,
        cell: ({ row }) =>
          row.original.is_active && canManage ? (
            <button
              type="button"
              className="btn h-6 px-2 text-[11px]"
              style={{ color: 'var(--color-danger-solid)' }}
              onClick={() => setRevokeTarget(row.original)}
            >
              <ShieldOff className="h-3 w-3" aria-hidden="true" />
              {t('setting.apiKey.revoke')}
            </button>
          ) : null,
      },
    ],
    [canManage, t],
  );

  const logColumns = useMemo<ColumnDef<ApiAccessLogRow>[]>(
    () => [
      {
        id: 'waktu',
        header: () => t('setting.apiKey.logs.waktu'),
        size: 130,
        cell: ({ row }) => (
          <span className="font-mono-num text-[11px]">
            {formatDateTime(row.original.created_at)}
          </span>
        ),
      },
      {
        id: 'owner_email',
        header: () => t('setting.apiKey.logs.owner'),
        size: 190,
        cell: ({ row }) => <span className="truncate text-[11px]">{row.original.owner_email ?? '-'}</span>,
      },
      {
        id: 'endpoint',
        header: () => t('setting.apiKey.logs.endpoint'),
        size: 240,
        cell: ({ row }) => (
          <span className="font-mono-num text-[10.5px]">
            {row.original.method ?? ''} {row.original.endpoint ?? '-'}
          </span>
        ),
      },
      {
        id: 'status_code',
        header: () => t('setting.apiKey.logs.status'),
        size: 80,
        cell: ({ row }) => (
          <Badge variant={row.original.status_code === 200 ? 'success' : 'warning'}>
            {row.original.status_code ?? '-'}
          </Badge>
        ),
      },
      {
        id: 'ip_address',
        header: () => t('setting.apiKey.logs.ip'),
        size: 110,
        cell: ({ row }) => (
          <span className="font-mono-num text-[11px]">{row.original.ip_address ?? '-'}</span>
        ),
      },
    ],
    [t],
  );

  return (
    <div className="space-y-3">
      <LedgerPanel
        title={t('setting.apiKey.title')}
        description={t('setting.apiKey.description', { total: meta?.total ?? 0 })}
        actions={<Badge variant="neutral">{t('setting.apiKey.scopeCount', { count: SCOPES.length })}</Badge>}
        bodyClassName="p-0"
      >
        <DockedToolbar
          search={{
            value: ownerFilter,
            onChange: (value) => {
              setOwnerFilter(value);
              setPage(1);
            },
            placeholder: t('setting.apiKey.searchPlaceholder'),
          }}
          trailing={
            <>
              <select
                value={activeFilter}
                onChange={(event) => {
                  setActiveFilter(event.target.value);
                  setPage(1);
                }}
                className="input h-[30px] w-[120px] cursor-pointer text-[11.5px]"
                aria-label={t('setting.apiKey.columns.status')}
              >
                <option value="">{t('common.all')}</option>
                <option value="active">{t('setting.apiKey.active')}</option>
                <option value="revoked">{t('setting.apiKey.revokedBadge')}</option>
              </select>
              <DockedToolbarButton
                icon={KeyRound}
                variant="primary"
                onClick={() => setCreateOpen(true)}
                disabled={!canManage}
              >
                {t('setting.apiKey.create')}
              </DockedToolbarButton>
              <DockedToolbarButton
                icon={RefreshCw}
                onClick={() => void keysQuery.refetch()}
                disabled={keysQuery.isFetching}
              >
                {t('common.refresh')}
              </DockedToolbarButton>
            </>
          }
        />

        <CompactDataGrid<ApiKeyRow>
          data={rows}
          columns={columns}
          frozenColumns={2}
          getRowId={(row) => String(row.id)}
          emptyMessage={t('setting.apiKey.empty')}
          manualPagination={{
            pageIndex: (meta?.page ?? 1) - 1,
            pageSize: meta?.page_size ?? pageSize,
            pageCount: meta?.total_pages ?? 1,
            totalRows: meta?.total ?? 0,
            onPageIndexChange: (index) => setPage(index + 1),
            onPageSizeChange: (size) => {
              setPageSize(size);
              setPage(1);
            },
          }}
        />
      </LedgerPanel>

      <LedgerPanel
        title={t('setting.apiKey.logsTitle')}
        description={t('setting.apiKey.logsDescription')}
        bodyClassName="p-0"
      >
        <CompactDataGrid<ApiAccessLogRow>
          data={logs}
          columns={logColumns}
          getRowId={(row) => String(row.id)}
          initialPageSize={10}
          emptyMessage={t('setting.apiKey.logsEmpty')}
        />
      </LedgerPanel>

      {/* Modal buat API key */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title={t('setting.apiKey.createTitle')}
        size="md"
        footer={
          <>
            <button type="button" className="btn" onClick={() => setCreateOpen(false)}>
              {t('common.cancel')}
            </button>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => createMutation.mutate()}
              disabled={
                createMutation.isPending ||
                !form.owner_email.includes('@') ||
                form.label.trim().length < 2 ||
                form.scopes.length === 0 ||
                !form.expires_at
              }
            >
              {t('setting.apiKey.createSubmit')}
            </button>
          </>
        }
      >
        <div className="grid gap-2 sm:grid-cols-2">
          <label className="block sm:col-span-2">
            <span className="label">{t('setting.apiKey.columns.owner')}</span>
            <input
              value={form.owner_email}
              onChange={(event) => setForm({ ...form, owner_email: event.target.value })}
              className="input"
              placeholder="mitra@salatiga.go.id"
            />
          </label>
          <label className="block sm:col-span-2">
            <span className="label">{t('setting.apiKey.columns.label')}</span>
            <input
              value={form.label}
              onChange={(event) => setForm({ ...form, label: event.target.value })}
              className="input"
              placeholder="Integrasi SIPD"
            />
          </label>
          <label className="block sm:col-span-2">
            <span className="label">{t('setting.apiKey.columns.expires')}</span>
            <input
              type="datetime-local"
              value={form.expires_at}
              onChange={(event) => setForm({ ...form, expires_at: event.target.value })}
              className="input font-mono-num"
            />
          </label>
          <div className="sm:col-span-2">
            <span className="label">{t('setting.apiKey.columns.scopes')}</span>
            <div className="mt-1 flex flex-wrap gap-2">
              {SCOPES.map((scope) => {
                const checked = form.scopes.includes(scope);

                return (
                  <label key={scope} className="flex items-center gap-1.5 text-[11.5px]">
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={(event) =>
                        setForm({
                          ...form,
                          scopes: event.target.checked
                            ? [...form.scopes, scope]
                            : form.scopes.filter((item) => item !== scope),
                        })
                      }
                      className="h-3.5 w-3.5"
                    />
                    <span className="font-mono-num">{scope}</span>
                  </label>
                );
              })}
            </div>
          </div>
        </div>
      </Modal>

      {/* Modal reveal key sekali */}
      <Modal
        open={created !== null}
        onClose={() => setCreated(null)}
        title={t('setting.apiKey.revealTitle')}
        size="md"
        footer={
          <button type="button" className="btn btn-primary" onClick={() => setCreated(null)}>
            {t('common.close')}
          </button>
        }
      >
        <div className="space-y-2.5">
          <p className="rounded-sm border border-warning bg-warning-bg px-2.5 py-1.5 text-[11.5px] text-warning">
            {t('setting.apiKey.revealWarning')}
          </p>
          <div className="flex items-stretch gap-1.5">
            <input
              readOnly
              value={created?.raw_key ?? ''}
              className="input flex-1 font-mono-num text-[11px]"
              aria-label={t('setting.apiKey.rawKey')}
            />
            <button
              type="button"
              className="btn"
              onClick={() => {
                if (created) {
                  void navigator.clipboard?.writeText(created.raw_key);
                  toast({ variant: 'success', title: t('setting.apiKey.copied') });
                }
              }}
            >
              <Copy className="h-3.5 w-3.5" aria-hidden="true" />
              {t('setting.apiKey.copy')}
            </button>
          </div>
          <p className="text-[11px] text-content-muted">
            {t('setting.apiKey.meta', {
              owner: created?.owner_email ?? '',
              expires: created ? formatDateTime(created.expires_at) : '',
            })}
          </p>
        </div>
      </Modal>

      <DestructiveConfirmModal
        open={revokeTarget !== null}
        onClose={() => setRevokeTarget(null)}
        onConfirm={() => {
          if (revokeTarget) {
            revokeMutation.mutate(revokeTarget);
          }
        }}
        title={t('setting.apiKey.revokeTitle')}
        message={t('setting.apiKey.revokeMessage', {
          label: revokeTarget?.label ?? '',
          owner: revokeTarget?.owner_email ?? '',
        })}
        isLoading={revokeMutation.isPending}
      />

      <p className={cn('text-[10.5px] text-content-muted')}>{t('setting.apiKey.footnote')}</p>
    </div>
  );
}
