import { useMemo, useState } from 'react';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import { Pencil, RefreshCw } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import {
  CompactDataGrid,
  DockedToolbar,
  DockedToolbarButton,
  LedgerPanel,
} from '@/components/ledger';
import { Badge } from '@/components/ui/Badge';
import { Modal } from '@/components/ui/Modal';
import { useToast } from '@/context/ToastContext';
import { api, ApiError, buildQueryString } from '@/lib/api';
import { formatDateTime } from '@/lib/format';
import type { PaginatedResponse } from '@/types/tpp-besaran';
import type { UserRole, UserRow, UserUpdatePayload } from '@/types/setting';

const ROLES: UserRole[] = ['super_admin', 'admin_utama', 'admin_kota', 'admin_opd', 'audit'];

interface UserForm {
  full_name: string;
  role: UserRole;
  unit_id: string;
  is_active: boolean;
  custom_permissions: string;
}

/** Tab Master Pengguna: filter, ubah role/unit/permission/status aktif. */
export function UsersTab() {
  const { t } = useTranslation();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState('');
  const [roleFilter, setRoleFilter] = useState('');
  const [activeFilter, setActiveFilter] = useState('');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);

  const [editing, setEditing] = useState<UserRow | null>(null);
  const [form, setForm] = useState<UserForm>({
    full_name: '',
    role: 'admin_opd',
    unit_id: '',
    is_active: true,
    custom_permissions: '',
  });

  const usersQuery = useQuery({
    queryKey: ['users-list', search, roleFilter, activeFilter, page, pageSize],
    queryFn: () =>
      api.get<PaginatedResponse<UserRow>>(
        `/users${buildQueryString({
          page,
          page_size: pageSize,
          search,
          role: roleFilter || undefined,
          is_active: activeFilter === '' ? undefined : activeFilter === 'active',
        })}`,
      ),
    placeholderData: (previousData) => previousData,
  });

  const rows = useMemo(() => usersQuery.data?.items ?? [], [usersQuery.data]);
  const meta = usersQuery.data?.meta;

  const saveMutation = useMutation({
    mutationFn: () => {
      if (!editing) {
        return Promise.resolve(null);
      }

      const payload: UserUpdatePayload = {
        full_name: form.full_name.trim(),
        role: form.role,
        unit_id: form.unit_id.trim().toUpperCase() || null,
        is_active: form.is_active,
        custom_permissions: form.custom_permissions
          .split(',')
          .map((item) => item.trim())
          .filter(Boolean),
      };

      return api.patch<UserRow>(`/users/${editing.id}`, payload);
    },
    onSuccess: () => {
      setEditing(null);
      void queryClient.invalidateQueries({ queryKey: ['users-list'] });
      toast({ variant: 'success', title: t('setting.users.saved') });
    },
    onError: (error) => {
      toast({
        variant: 'error',
        title: t('toast.error'),
        description: error instanceof ApiError ? error.message : String(error),
      });
    },
  });

  const openEdit = (row: UserRow) => {
    setEditing(row);
    setForm({
      full_name: row.full_name,
      role: row.role,
      unit_id: row.unit_id ?? '',
      is_active: row.is_active,
      custom_permissions: (row.custom_permissions ?? []).join(', '),
    });
  };

  const columns = useMemo<ColumnDef<UserRow>[]>(
    () => [
      {
        id: 'email',
        header: () => t('setting.users.columns.email'),
        size: 220,
        cell: ({ row }) => <span className="truncate text-[11.5px]">{row.original.email}</span>,
      },
      {
        id: 'full_name',
        header: () => t('setting.users.columns.nama'),
        size: 180,
        cell: ({ row }) => <span className="truncate font-medium">{row.original.full_name}</span>,
      },
      {
        id: 'role',
        header: () => t('setting.users.columns.role'),
        size: 130,
        cell: ({ row }) => (
          <Badge variant={row.original.role === 'super_admin' ? 'accent' : 'neutral'}>
            {t(`role.${row.original.role}`)}
          </Badge>
        ),
      },
      {
        id: 'unit_id',
        header: () => t('setting.users.columns.unit'),
        size: 110,
        cell: ({ row }) => (
          <span className="font-mono-num">{row.original.unit_id ?? '-'}</span>
        ),
      },
      {
        id: 'status',
        header: () => t('setting.users.columns.status'),
        size: 100,
        cell: ({ row }) =>
          row.original.is_active ? (
            <Badge variant="success" dot>
              {t('setting.users.active')}
            </Badge>
          ) : (
            <Badge variant="danger">{t('setting.users.inactive')}</Badge>
          ),
      },
      {
        id: 'last_login_at',
        header: () => t('setting.users.columns.lastLogin'),
        size: 140,
        cell: ({ row }) => (
          <span className="font-mono-num text-[11px]">
            {row.original.last_login_at ? formatDateTime(row.original.last_login_at) : '-'}
          </span>
        ),
      },
      {
        id: 'aksi',
        header: () => <span className="sr-only">{t('common.actions')}</span>,
        size: 60,
        enableSorting: false,
        cell: ({ row }) => (
          <button
            type="button"
            className="btn-icon h-6 w-6"
            onClick={() => openEdit(row.original)}
            aria-label={t('common.edit')}
            title={t('common.edit')}
          >
            <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        ),
      },
    ],
     
    [t],
  );

  return (
    <div className="space-y-3">
      <LedgerPanel
        title={t('setting.users.title')}
        description={t('setting.users.description', { total: meta?.total ?? 0 })}
        actions={<Badge variant="neutral">{t('setting.users.roleCount', { count: rows.length })}</Badge>}
        bodyClassName="p-0"
      >
        <DockedToolbar
          search={{
            value: search,
            onChange: (value) => {
              setSearch(value);
              setPage(1);
            },
            placeholder: t('setting.users.searchPlaceholder'),
          }}
          trailing={
            <>
              <select
                value={roleFilter}
                onChange={(event) => {
                  setRoleFilter(event.target.value);
                  setPage(1);
                }}
                className="input h-[30px] w-[140px] cursor-pointer text-[11.5px]"
                aria-label={t('setting.users.columns.role')}
              >
                <option value="">{t('common.all')}</option>
                {ROLES.map((role) => (
                  <option key={role} value={role}>
                    {t(`role.${role}`)}
                  </option>
                ))}
              </select>
              <select
                value={activeFilter}
                onChange={(event) => {
                  setActiveFilter(event.target.value);
                  setPage(1);
                }}
                className="input h-[30px] w-[120px] cursor-pointer text-[11.5px]"
                aria-label={t('setting.users.columns.status')}
              >
                <option value="">{t('common.all')}</option>
                <option value="active">{t('setting.users.active')}</option>
                <option value="inactive">{t('setting.users.inactive')}</option>
              </select>
              <DockedToolbarButton
                icon={RefreshCw}
                onClick={() => void usersQuery.refetch()}
                disabled={usersQuery.isFetching}
              >
                {t('common.refresh')}
              </DockedToolbarButton>
            </>
          }
        />

        <CompactDataGrid<UserRow>
          data={rows}
          columns={columns}
          frozenColumns={2}
          getRowId={(row) => String(row.id)}
          emptyMessage={t('setting.users.empty')}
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

      <Modal
        open={editing !== null}
        onClose={() => setEditing(null)}
        title={t('setting.users.editTitle', { email: editing?.email ?? '' })}
        size="md"
        footer={
          <>
            <button type="button" className="btn" onClick={() => setEditing(null)}>
              {t('common.cancel')}
            </button>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => saveMutation.mutate()}
              disabled={saveMutation.isPending || form.full_name.trim().length < 2}
            >
              {t('common.save')}
            </button>
          </>
        }
      >
        <div className="grid gap-2 sm:grid-cols-2">
          <label className="block sm:col-span-2">
            <span className="label">{t('setting.users.columns.nama')}</span>
            <input
              value={form.full_name}
              onChange={(event) => setForm({ ...form, full_name: event.target.value })}
              className="input"
            />
          </label>
          <label className="block">
            <span className="label">{t('setting.users.columns.role')}</span>
            <select
              value={form.role}
              onChange={(event) => setForm({ ...form, role: event.target.value as UserRole })}
              className="input cursor-pointer"
            >
              {ROLES.map((role) => (
                <option key={role} value={role}>
                  {t(`role.${role}`)}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="label">{t('setting.users.columns.unit')}</span>
            <input
              value={form.unit_id}
              onChange={(event) => setForm({ ...form, unit_id: event.target.value.toUpperCase() })}
              className="input font-mono-num"
              placeholder="DINKES"
            />
          </label>
          <label className="block sm:col-span-2">
            <span className="label">{t('setting.users.customPermissions')}</span>
            <input
              value={form.custom_permissions}
              onChange={(event) => setForm({ ...form, custom_permissions: event.target.value })}
              className="input font-mono-num"
              placeholder="masters.tpp.write, pengajuan.read"
            />
          </label>
          <label className="col-span-2 flex items-center gap-2">
            <input
              type="checkbox"
              checked={form.is_active}
              onChange={(event) => setForm({ ...form, is_active: event.target.checked })}
              className="h-3.5 w-3.5"
            />
            <span className="text-[12px] text-content-secondary">
              {t('setting.users.isActiveCheckbox')}
            </span>
          </label>
        </div>
      </Modal>
    </div>
  );
}
