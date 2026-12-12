import { useMemo, useState } from 'react';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import { AlertCircle, Lock, LockOpen, Pencil, Plus, RefreshCw, Trash2 } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import {
  CompactDataGrid,
  DockedToolbar,
  DockedToolbarButton,
  LedgerPanel,
} from '@/components/ledger';
import { ImportPanel } from '@/components/master/ImportPanel';
import { Badge } from '@/components/ui/Badge';
import { DestructiveConfirmModal } from '@/components/ui/DestructiveConfirmModal';
import { Modal } from '@/components/ui/Modal';
import { SkeletonTable } from '@/components/ui/SkeletonTable';
import { useAuth } from '@/context/AuthContext';
import { useToast } from '@/context/ToastContext';
import { api, ApiError, buildQueryString } from '@/lib/api';
import { formatDateTime } from '@/lib/format';
import type { PaginatedResponse } from '@/types/tpp-besaran';
import type {
  PtkpLockStatus,
  PtkpPayload,
  PtkpRow,
  StatusKawin,
} from '@/types/master';

const WRITE_ROLES = new Set(['super_admin', 'admin_utama', 'admin_kota']);

interface PtkpFormState {
  nip: string;
  nama: string;
  status_kawin: StatusKawin;
  jumlah_tanggungan: number;
}

const EMPTY_FORM: PtkpFormState = {
  nip: '',
  nama: '',
  status_kawin: 'TK',
  jumlah_tanggungan: 0,
};

/**
 * Master PTKP Tahunan & Hard-Lock Coretax (`prd.md` §5.1).
 * Sebelum lock: CRUD penuh. Pasca-lock: read-only + Insert-Only ASN baru.
 */
export function MasterPtkpPage() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const canWrite = user ? WRITE_ROLES.has(user.role) : false;

  const currentYear = new Date().getFullYear();
  const [tahun, setTahun] = useState(currentYear);
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<PtkpRow | null>(null);
  const [form, setForm] = useState<PtkpFormState>(EMPTY_FORM);
  const [deleteTarget, setDeleteTarget] = useState<PtkpRow | null>(null);
  const [lockOpen, setLockOpen] = useState(false);
  const [statementAccepted, setStatementAccepted] = useState(false);

  const listQuery = useQuery({
    queryKey: ['ptkp-list', tahun, search, page, pageSize],
    queryFn: () =>
      api.get<PaginatedResponse<PtkpRow>>(
        `/masters/ptkp${buildQueryString({ tahun, search, page, page_size: pageSize })}`,
      ),
    placeholderData: (previousData) => previousData,
  });

  const lockQuery = useQuery({
    queryKey: ['ptkp-lock', tahun],
    queryFn: () => api.get<PtkpLockStatus>(`/masters/ptkp/lock${buildQueryString({ tahun })}`),
  });

  const rows = useMemo(() => listQuery.data?.items ?? [], [listQuery.data]);
  const meta = listQuery.data?.meta;
  const locked = lockQuery.data?.is_locked ?? false;

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ['ptkp-list'] });
    void queryClient.invalidateQueries({ queryKey: ['ptkp-lock'] });
    void queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
  };

  const handleError = (error: unknown) => {
    toast({
      variant: 'error',
      title: t('toast.error'),
      description: error instanceof ApiError ? error.message : String(error),
    });
  };

  const openCreate = () => {
    setEditing(null);
    setForm(EMPTY_FORM);
    setFormOpen(true);
  };

  const openEdit = (row: PtkpRow) => {
    setEditing(row);
    setForm({
      nip: row.nip,
      nama: row.nama,
      status_kawin: row.status_kawin,
      jumlah_tanggungan: row.jumlah_tanggungan,
    });
    setFormOpen(true);
  };

  const saveMutation = useMutation({
    mutationFn: async (): Promise<void> => {
      if (editing) {
        await api.put<PtkpRow>(`/masters/ptkp/${editing.id}`, {
          nama: form.nama,
          status_kawin: form.status_kawin,
          jumlah_tanggungan: form.jumlah_tanggungan,
        });

        return;
      }

      const payload: PtkpPayload = {
        nip: form.nip.trim(),
        nama: form.nama.trim(),
        status_kawin: form.status_kawin,
        jumlah_tanggungan: form.jumlah_tanggungan,
      };
      const path = locked ? `/masters/ptkp/${tahun}/add-new` : `/masters/ptkp/${tahun}`;

      await api.post<PtkpRow>(path, payload);
    },
    onSuccess: () => {
      setFormOpen(false);
      invalidate();
      toast({ variant: 'success', title: t('ptkp.saved') });
    },
    onError: handleError,
  });

  const deleteMutation = useMutation({
    mutationFn: (row: PtkpRow) => api.delete<void>(`/masters/ptkp/${row.id}`),
    onSuccess: () => {
      setDeleteTarget(null);
      invalidate();
      toast({ variant: 'success', title: t('ptkp.deleted') });
    },
    onError: handleError,
  });

  const lockMutation = useMutation({
    mutationFn: () =>
      api.post<PtkpLockStatus>(`/masters/ptkp/${tahun}/lock`, { statement_accepted: true }),
    onSuccess: () => {
      setLockOpen(false);
      setStatementAccepted(false);
      invalidate();
      toast({ variant: 'success', title: t('ptkp.lockedMsg') });
    },
    onError: handleError,
  });

  const columns = useMemo<ColumnDef<PtkpRow>[]>(
    () => [
      {
        id: 'no',
        header: () => t('ptkp.columns.no'),
        size: 44,
        cell: ({ row }) => (
          <span className="font-mono-num text-content-muted">
            {((meta?.page ?? 1) - 1) * (meta?.page_size ?? pageSize) + row.index + 1}
          </span>
        ),
      },
      {
        id: 'nip',
        header: () => t('ptkp.columns.nip'),
        size: 190,
        cell: ({ row }) => <span className="font-mono-num text-[11.5px]">{row.original.nip}</span>,
      },
      {
        id: 'nama',
        header: () => t('ptkp.columns.nama'),
        size: 220,
        cell: ({ row }) => (
          <span className="inline-flex items-center gap-1">
            <span className="truncate font-medium">{row.original.nama}</span>
            {row.original.is_midyear_addition ? (
              <Badge variant="info">{t('ptkp.midyear')}</Badge>
            ) : null}
          </span>
        ),
      },
      {
        id: 'status_kawin',
        header: () => t('ptkp.columns.statusKawin'),
        size: 100,
        cell: ({ row }) => (
          <Badge variant="neutral">{row.original.status_kawin}</Badge>
        ),
      },
      {
        id: 'jumlah_tanggungan',
        header: () => t('ptkp.columns.tanggungan'),
        size: 110,
        cell: ({ row }) => (
          <span className="font-mono-num">{row.original.jumlah_tanggungan}</span>
        ),
      },
      {
        id: 'ter_category',
        header: () => t('ptkp.columns.terCategory'),
        size: 110,
        cell: ({ row }) => (
          <Badge variant={row.original.ter_category === 'C' ? 'accent' : 'success'}>
            {t('ptkp.terLabel', { kategori: row.original.ter_category })}
          </Badge>
        ),
      },
      {
        id: 'created_at',
        header: () => t('ptkp.columns.createdAt'),
        size: 130,
        cell: ({ row }) => (
          <span className="font-mono-num text-[11px]">
            {formatDateTime(row.original.created_at)}
          </span>
        ),
      },
      {
        id: 'aksi',
        header: () => <span className="sr-only">{t('ptkp.columns.aksi')}</span>,
        size: 90,
        enableSorting: false,
        cell: ({ row }) => (
          <div className="flex items-center gap-1">
            <button
              type="button"
              className="btn-icon h-6 w-6"
              onClick={() => openEdit(row.original)}
              disabled={!canWrite || locked}
              aria-label={t('common.edit')}
              title={t('common.edit')}
            >
              <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
            <button
              type="button"
              className="btn-icon h-6 w-6"
              style={{ color: 'var(--color-danger-solid)' }}
              onClick={() => setDeleteTarget(row.original)}
              disabled={!canWrite || locked}
              aria-label={t('common.delete')}
              title={t('common.delete')}
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        ),
      },
    ],
     
    [canWrite, locked, meta?.page, meta?.page_size, pageSize, t],
  );

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-page-title text-content-primary">{t('ptkp.title')}</h1>
          <p className="mt-0.5 max-w-3xl text-[12px] leading-relaxed text-content-secondary">
            {t('ptkp.description')}
          </p>
        </div>

        <div className="flex items-end gap-2">
          <label className="block">
            <span className="label">{t('ptkp.tahun')}</span>
            <input
              type="number"
              min={2000}
              max={2100}
              value={tahun}
              onChange={(event) => {
                setTahun(Number(event.target.value) || currentYear);
                setPage(1);
              }}
              className="input h-[30px] w-[100px] font-mono-num"
            />
          </label>
          <div className="flex items-center gap-1.5 pb-0.5">
            {locked ? (
              <Badge variant="success" icon={<Lock className="h-3 w-3" aria-hidden="true" />}>
                {t('ptkp.locked')}
              </Badge>
            ) : (
              <Badge variant="warning" icon={<LockOpen className="h-3 w-3" aria-hidden="true" />}>
                {t('ptkp.unlocked')}
              </Badge>
            )}
          </div>
        </div>
      </div>

      {locked ? (
        <p className="rounded-sm border border-warning bg-warning-bg px-2.5 py-1.5 text-[11.5px] text-warning">
          {t('ptkp.lockedNotice')}
        </p>
      ) : null}

      <LedgerPanel
        title={t('ptkp.panelTitle')}
        description={t('ptkp.panelDescription', { total: meta?.total ?? 0 })}
        actions={
          lockQuery.data?.locked_at ? (
            <Badge variant="neutral">
              {t('ptkp.lockedAt')}: {formatDateTime(lockQuery.data.locked_at)}
            </Badge>
          ) : null
        }
        bodyClassName="p-0"
      >
        <DockedToolbar
          search={{
            value: search,
            onChange: (value) => {
              setSearch(value);
              setPage(1);
            },
            placeholder: t('ptkp.searchPlaceholder'),
          }}
        >
          <DockedToolbarButton
            icon={Plus}
            variant="primary"
            onClick={openCreate}
            disabled={!canWrite}
          >
            {t(locked ? 'ptkp.addNew' : 'ptkp.add')}
          </DockedToolbarButton>

          {!locked ? (
            <DockedToolbarButton
              icon={Lock}
              onClick={() => {
                setStatementAccepted(false);
                setLockOpen(true);
              }}
              disabled={!canWrite || lockQuery.isLoading}
            >
              {t('ptkp.lockAction')}
            </DockedToolbarButton>
          ) : null}

          <DockedToolbarButton
            icon={RefreshCw}
            onClick={() => {
              void listQuery.refetch();
              void lockQuery.refetch();
            }}
            disabled={listQuery.isFetching}
          >
            {t('common.refresh')}
          </DockedToolbarButton>
        </DockedToolbar>

        {listQuery.isLoading ? (
          <div className="p-3">
            <SkeletonTable rows={6} columns={7} />
          </div>
        ) : listQuery.isError ? (
          <div className="flex flex-col items-center gap-2 p-8 text-center">
            <AlertCircle
              className="h-6 w-6"
              style={{ color: 'var(--color-danger)' }}
              aria-hidden="true"
            />
            <p className="text-[12.5px] text-content-secondary">
              {listQuery.error instanceof ApiError
                ? listQuery.error.message
                : t('ptkp.loadError')}
            </p>
            <button type="button" className="btn" onClick={() => void listQuery.refetch()}>
              {t('common.refresh')}
            </button>
          </div>
        ) : (
          <CompactDataGrid<PtkpRow>
            data={rows}
            columns={columns}
            frozenColumns={3}
            getRowId={(row) => String(row.id)}
            emptyMessage={t('ptkp.empty')}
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
        )}
      </LedgerPanel>

      {/* Import PTKP (sebelum lock) / Insert-Only tetap tersedia pasca-lock */}
      <ImportPanel
        label={t('ptkp.importTitle')}
        description={t('ptkp.importDescription')}
        templatePath="/masters/ptkp/template"
        importPath={`/masters/ptkp/import${buildQueryString({ tahun })}`}
        templateFilename="template-ptkp.xlsx"
        onImported={invalidate}
      />

      {/* Modal Tambah/Ubah PTKP */}
      <Modal
        open={formOpen}
        onClose={() => setFormOpen(false)}
        title={
          editing
            ? t('ptkp.editTitle')
            : locked
              ? t('ptkp.addNewTitle')
              : t('ptkp.addTitle')
        }
        size="sm"
        footer={
          <>
            <button type="button" className="btn" onClick={() => setFormOpen(false)}>
              {t('common.cancel')}
            </button>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => saveMutation.mutate()}
              disabled={
                saveMutation.isPending ||
                form.nama.trim() === '' ||
                (!editing && form.nip.trim() === '')
              }
            >
              {t('common.save')}
            </button>
          </>
        }
      >
        <div className="grid gap-2 sm:grid-cols-2">
          <label className="block sm:col-span-2">
            <span className="label">{t('ptkp.columns.nip')}</span>
            <input
              value={form.nip}
              onChange={(event) => setForm({ ...form, nip: event.target.value })}
              className="input font-mono-num"
              disabled={Boolean(editing)}
              placeholder="198501012010011001"
            />
          </label>
          <label className="block sm:col-span-2">
            <span className="label">{t('ptkp.columns.nama')}</span>
            <input
              value={form.nama}
              onChange={(event) => setForm({ ...form, nama: event.target.value })}
              className="input"
              placeholder="Nama lengkap"
            />
          </label>
          <label className="block">
            <span className="label">{t('ptkp.columns.statusKawin')}</span>
            <select
              value={form.status_kawin}
              onChange={(event) =>
                setForm({ ...form, status_kawin: event.target.value as StatusKawin })
              }
              className="input cursor-pointer"
            >
              <option value="TK">TK</option>
              <option value="K">K</option>
            </select>
          </label>
          <label className="block">
            <span className="label">{t('ptkp.columns.tanggungan')}</span>
            <input
              type="number"
              min={0}
              max={3}
              value={form.jumlah_tanggungan}
              onChange={(event) =>
                setForm({
                  ...form,
                  jumlah_tanggungan: Math.max(0, Math.min(3, Number(event.target.value) || 0)),
                })
              }
              className="input font-mono-num"
            />
          </label>
        </div>
      </Modal>

      {/* Modal Hard-Lock Coretax */}
      <Modal
        open={lockOpen}
        onClose={() => setLockOpen(false)}
        title={t('ptkp.lockTitle')}
        size="sm"
        footer={
          <>
            <button type="button" className="btn" onClick={() => setLockOpen(false)}>
              {t('common.cancel')}
            </button>
            <button
              type="button"
              className="btn btn-danger"
              onClick={() => lockMutation.mutate()}
              disabled={!statementAccepted || lockMutation.isPending}
            >
              {t('ptkp.lockConfirm')}
            </button>
          </>
        }
      >
        <div className="space-y-2.5">
          <p className="text-[12px] leading-relaxed text-content-secondary">
            {t('ptkp.lockMessage', { tahun })}
          </p>
          <label className="flex items-start gap-2 rounded-sm border border-rule px-2.5 py-2">
            <input
              type="checkbox"
              checked={statementAccepted}
              onChange={(event) => setStatementAccepted(event.target.checked)}
              className="mt-0.5 h-3.5 w-3.5 accent-[color:var(--color-accent)]"
            />
            <span className="text-[11.5px] leading-relaxed text-content-secondary">
              {t('ptkp.lockStatement')}
            </span>
          </label>
        </div>
      </Modal>

      <DestructiveConfirmModal
        open={deleteTarget !== null}
        onClose={() => setDeleteTarget(null)}
        onConfirm={() => {
          if (deleteTarget) {
            deleteMutation.mutate(deleteTarget);
          }
        }}
        title={t('ptkp.deleteTitle')}
        message={t('ptkp.deleteMessage', {
          nip: deleteTarget?.nip ?? '',
          nama: deleteTarget?.nama ?? '',
        })}
        isLoading={deleteMutation.isPending}
      />
    </div>
  );
}
