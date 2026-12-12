import { useMemo, useState } from 'react';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import type { ColumnDef } from '@tanstack/react-table';
import {
  AlertCircle,
  Calculator,
  FileText,
  Pencil,
  Plus,
  RefreshCw,
  Trash2,
} from 'lucide-react';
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
import { downloadFile } from '@/lib/download';
import { formatMoney, getCurrentPeriod } from '@/lib/tppBesaran';
import type { PaginatedResponse } from '@/types/tpp-besaran';
import type {
  KategoriFinal,
  SpecialFinalCalculateResult,
  SpecialFinalPayload,
  SpecialFinalRow,
} from '@/types/master';

const WRITE_ROLES = new Set(['super_admin', 'admin_utama', 'admin_kota']);
const KATEGORI: KategoriFinal[] = ['PLT_PLH_PJ', 'TUBEL_BEASISWA', 'PENUGASAN'];

interface SfForm {
  kategori: KategoriFinal;
  nip: string;
  nama: string;
  jabatan_definitif: string;
  jabatan_dirangkap: string;
  tgl_mulai: string;
  tgl_selesai: string;
  tpp_bk: string;
  tpp_pk: string;
  tpp_kk: string;
  tpp_kp: string;
  pot_nrb: string;
  tarif_pph_final: string;
  nomor_rekening: string;
  npwp: string;
}

function emptyForm(): SfForm {
  return {
    kategori: 'PLT_PLH_PJ',
    nip: '',
    nama: '',
    jabatan_definitif: '',
    jabatan_dirangkap: '',
    tgl_mulai: '',
    tgl_selesai: '',
    tpp_bk: '0',
    tpp_pk: '0',
    tpp_kk: '0',
    tpp_kp: '0',
    pot_nrb: '0',
    tarif_pph_final: '20',
    nomor_rekening: '',
    npwp: '',
  };
}

function formFromRow(row: SpecialFinalRow): SfForm {
  return {
    kategori: row.kategori,
    nip: row.nip,
    nama: row.nama,
    jabatan_definitif: row.jabatan_definitif ?? '',
    jabatan_dirangkap: row.jabatan_dirangkap ?? '',
    tgl_mulai: row.tgl_mulai ?? '',
    tgl_selesai: row.tgl_selesai ?? '',
    tpp_bk: row.tpp_bk,
    tpp_pk: row.tpp_pk,
    tpp_kk: row.tpp_kk,
    tpp_kp: row.tpp_kp,
    pot_nrb: row.pot_nrb,
    tarif_pph_final: row.tarif_pph_final,
    nomor_rekening: row.nomor_rekening ?? '',
    npwp: row.npwp ?? '',
  };
}

/**
 * Master Khusus PPh 21 Final (`prd.md` §5.1): Plt/Plh/Pj, Tugas Belajar,
 * dan PNS Penugasan. PPh Final dihitung otomatis oleh backend.
 */
export function MasterPphFinalPage() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const canWrite = user ? WRITE_ROLES.has(user.role) : false;

  const [periode, setPeriode] = useState(getCurrentPeriod);
  const [unitId, setUnitId] = useState('');
  const [kategoriFilter, setKategoriFilter] = useState('');
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(25);

  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<SpecialFinalRow | null>(null);
  const [form, setForm] = useState<SfForm>(emptyForm);
  const [deleteTarget, setDeleteTarget] = useState<SpecialFinalRow | null>(null);

  const listQuery = useQuery({
    queryKey: ['pph-final-list', periode, unitId, kategoriFilter, search, page, pageSize],
    queryFn: () =>
      api.get<PaginatedResponse<SpecialFinalRow>>(
        `/masters/special-final-tpp${buildQueryString({
          periode,
          unit_id: unitId,
          kategori: kategoriFilter,
          search,
          page,
          page_size: pageSize,
        })}`,
      ),
    placeholderData: (previousData) => previousData,
  });

  const rows = useMemo(() => listQuery.data?.items ?? [], [listQuery.data]);
  const meta = listQuery.data?.meta;

  const invalidate = () => {
    void queryClient.invalidateQueries({ queryKey: ['pph-final-list'] });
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
    setForm(emptyForm());
    setFormOpen(true);
  };

  const openEdit = (row: SpecialFinalRow) => {
    setEditing(row);
    setForm(formFromRow(row));
    setFormOpen(true);
  };

  const buildPayload = (): SpecialFinalPayload => ({
    periode,
    unit_id: unitId.trim().toUpperCase(),
    kategori: form.kategori,
    nip: form.nip.trim(),
    nama: form.nama.trim(),
    jabatan_definitif: form.jabatan_definitif.trim() || null,
    jabatan_dirangkap: form.jabatan_dirangkap.trim() || null,
    tgl_mulai: form.tgl_mulai || null,
    tgl_selesai: form.tgl_selesai || null,
    tpp_bk: form.tpp_bk || '0',
    tpp_pk: form.tpp_pk || '0',
    tpp_kk: form.tpp_kk || '0',
    tpp_kp: form.tpp_kp || '0',
    pot_nrb: form.pot_nrb || '0',
    tarif_pph_final: form.tarif_pph_final || '0',
    nomor_rekening: form.nomor_rekening.trim() || null,
    npwp: form.npwp.trim() || null,
  });

  const saveMutation = useMutation({
    mutationFn: async (): Promise<void> => {
      const payload = buildPayload();

      if (editing) {
        await api.put<SpecialFinalRow>(`/masters/special-final-tpp/${editing.id}`, payload);

        return;
      }

      await api.post<SpecialFinalRow>('/masters/special-final-tpp', payload);
    },
    onSuccess: () => {
      setFormOpen(false);
      invalidate();
      toast({ variant: 'success', title: t('specialFinal.saved') });
    },
    onError: handleError,
  });

  const deleteMutation = useMutation({
    mutationFn: (row: SpecialFinalRow) =>
      api.delete<void>(`/masters/special-final-tpp/${row.id}`),
    onSuccess: () => {
      setDeleteTarget(null);
      invalidate();
      toast({ variant: 'success', title: t('specialFinal.deleted') });
    },
    onError: handleError,
  });

  const calculateMutation = useMutation({
    mutationFn: () =>
      api.post<SpecialFinalCalculateResult>('/masters/special-final-tpp/calculate', {
        periode,
        unit_id: unitId.trim().toUpperCase(),
      }),
    onSuccess: (result) => {
      invalidate();
      toast({
        variant: 'success',
        title: t('specialFinal.calculated', { count: result.processed }),
        description: `${t('specialFinal.totalPph')}: Rp ${formatMoney(result.total_pph21_final)}`,
      });
    },
    onError: handleError,
  });

  const handlePrintC1 = async () => {
    try {
      await downloadFile(
        `/exports/special-final${buildQueryString({ periode, unit_id: unitId, format: 'pdf' })}`,
        `Lampiran-C1-${unitId}-${periode}.pdf`,
      );
    } catch (error) {
      handleError(error);
    }
  };

  const columns = useMemo<ColumnDef<SpecialFinalRow>[]>(
    () => [
      {
        id: 'no',
        header: () => t('specialFinal.columns.no'),
        size: 42,
        cell: ({ row }) => (
          <span className="font-mono-num text-content-muted">
            {((meta?.page ?? 1) - 1) * (meta?.page_size ?? pageSize) + row.index + 1}
          </span>
        ),
      },
      {
        id: 'nip',
        header: () => t('specialFinal.columns.nip'),
        size: 186,
        cell: ({ row }) => <span className="font-mono-num text-[11.5px]">{row.original.nip}</span>,
      },
      {
        id: 'nama',
        header: () => t('specialFinal.columns.nama'),
        size: 190,
        cell: ({ row }) => <span className="truncate font-medium">{row.original.nama}</span>,
      },
      {
        id: 'kategori',
        header: () => t('specialFinal.columns.kategori'),
        size: 150,
        cell: ({ row }) => (
          <Badge variant={row.original.kategori === 'PLT_PLH_PJ' ? 'accent' : 'neutral'}>
            {t(`specialFinal.kategori.${row.original.kategori}`)}
          </Badge>
        ),
      },
      {
        id: 'jabatan_dirangkap',
        header: () => t('specialFinal.columns.jabatan'),
        size: 170,
        cell: ({ row }) => <span className="truncate">{row.original.jabatan_dirangkap ?? '-'}</span>,
      },
      {
        id: 'tpp_kriteria',
        header: () => t('specialFinal.columns.kriteria'),
        size: 130,
        cell: ({ row }) => (
          <span className="font-mono-num">{formatMoney(row.original.tpp_kriteria)}</span>
        ),
      },
      {
        id: 'pot_nrb',
        header: () => t('specialFinal.columns.potNrb'),
        size: 110,
        cell: ({ row }) => (
          <span className="font-mono-num">{formatMoney(row.original.pot_nrb)}</span>
        ),
      },
      {
        id: 'tarif',
        header: () => t('specialFinal.columns.tarif'),
        size: 84,
        cell: ({ row }) => (
          <span className="font-mono-num">{Number(row.original.tarif_pph_final).toFixed(2)}%</span>
        ),
      },
      {
        id: 'pph21_final',
        header: () => t('specialFinal.columns.pphFinal'),
        size: 126,
        cell: ({ row }) => (
          <span className="font-mono-num">{formatMoney(row.original.pph21_final)}</span>
        ),
      },
      {
        id: 'tpp_diterima',
        header: () => t('specialFinal.columns.diterima'),
        size: 130,
        cell: ({ row }) => (
          <span className="font-mono-num font-semibold text-accent">
            {formatMoney(row.original.tpp_diterima)}
          </span>
        ),
      },
      {
        id: 'aksi',
        header: () => <span className="sr-only">{t('common.actions')}</span>,
        size: 86,
        enableSorting: false,
        cell: ({ row }) => (
          <div className="flex items-center gap-1">
            <button
              type="button"
              className="btn-icon h-6 w-6"
              onClick={() => openEdit(row.original)}
              disabled={!canWrite}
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
              disabled={!canWrite}
              aria-label={t('common.delete')}
              title={t('common.delete')}
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        ),
      },
    ],
     
    [canWrite, meta?.page, meta?.page_size, pageSize, t],
  );

  const totals = useMemo(
    () => ({
      kriteria: rows.reduce((total, row) => total + Number(row.tpp_kriteria || 0), 0),
      pph: rows.reduce((total, row) => total + Number(row.pph21_final || 0), 0),
      diterima: rows.reduce((total, row) => total + Number(row.tpp_diterima || 0), 0),
    }),
    [rows],
  );

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-page-title text-content-primary">{t('specialFinal.title')}</h1>
          <p className="mt-0.5 max-w-3xl text-[12px] leading-relaxed text-content-secondary">
            {t('specialFinal.description')}
          </p>
        </div>

        <div className="flex flex-wrap items-end gap-2">
          <label className="block">
            <span className="label">{t('specialFinal.periode')}</span>
            <input
              type="month"
              value={periode}
              onChange={(event) => {
                setPeriode(event.target.value);
                setPage(1);
              }}
              className="input h-[30px] w-[140px] font-mono-num"
            />
          </label>
          <label className="block">
            <span className="label">{t('specialFinal.unitId')}</span>
            <input
              value={unitId}
              onChange={(event) => {
                setUnitId(event.target.value.toUpperCase());
                setPage(1);
              }}
              className="input h-[30px] w-[120px] font-mono-num"
              placeholder="DINKES"
            />
          </label>
          <label className="block">
            <span className="label">{t('specialFinal.columns.kategori')}</span>
            <select
              value={kategoriFilter}
              onChange={(event) => {
                setKategoriFilter(event.target.value);
                setPage(1);
              }}
              className="input h-[30px] w-[150px] cursor-pointer text-[11.5px]"
            >
              <option value="">{t('common.all')}</option>
              {KATEGORI.map((kategori) => (
                <option key={kategori} value={kategori}>
                  {t(`specialFinal.kategori.${kategori}`)}
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>

      <LedgerPanel
        title={t('specialFinal.panelTitle')}
        description={t('specialFinal.panelDescription', { total: meta?.total ?? 0 })}
        actions={
          <Badge variant="neutral">
            {t('specialFinal.totalHalaman', { count: rows.length })}
          </Badge>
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
            placeholder: t('specialFinal.searchPlaceholder'),
          }}
        >
          <DockedToolbarButton
            icon={Plus}
            variant="primary"
            onClick={openCreate}
            disabled={!canWrite || !unitId.trim()}
          >
            {t('specialFinal.add')}
          </DockedToolbarButton>

          <DockedToolbarButton
            icon={Calculator}
            onClick={() => {
              if (unitId.trim()) {
                calculateMutation.mutate();
              }
            }}
            disabled={!canWrite || !unitId.trim() || calculateMutation.isPending}
          >
            {t('specialFinal.calculate')}
          </DockedToolbarButton>

          <DockedToolbarButton
            icon={FileText}
            onClick={() => void handlePrintC1()}
            disabled={!unitId.trim()}
          >
            {t('specialFinal.printC1')}
          </DockedToolbarButton>

          <DockedToolbarButton
            icon={RefreshCw}
            onClick={() => void listQuery.refetch()}
            disabled={listQuery.isFetching}
          >
            {t('common.refresh')}
          </DockedToolbarButton>
        </DockedToolbar>

        {listQuery.isLoading ? (
          <div className="p-3">
            <SkeletonTable rows={6} columns={9} />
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
                : t('specialFinal.loadError')}
            </p>
            <button type="button" className="btn" onClick={() => void listQuery.refetch()}>
              {t('common.refresh')}
            </button>
          </div>
        ) : (
          <CompactDataGrid<SpecialFinalRow>
            data={rows}
            columns={columns}
            frozenColumns={3}
            getRowId={(row) => String(row.id)}
            emptyMessage={t('specialFinal.empty')}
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
            footer={
              <div className="flex flex-wrap items-center gap-x-6 gap-y-1">
                <span className="text-grid-header uppercase text-content-secondary">
                  {t('grid.total')}
                </span>
                <span className="font-mono-num">
                  {t('specialFinal.columns.kriteria')}: {formatMoney(totals.kriteria)}
                </span>
                <span className="font-mono-num">
                  {t('specialFinal.columns.pphFinal')}: {formatMoney(totals.pph)}
                </span>
                <span className="font-mono-num" style={{ color: 'var(--accent-primary)' }}>
                  {t('specialFinal.columns.diterima')}: {formatMoney(totals.diterima)}
                </span>
              </div>
            }
          />
        )}
      </LedgerPanel>

      <ImportPanel
        label={t('specialFinal.importTitle')}
        description={t('specialFinal.importDescription')}
        templatePath="/masters/special-final-tpp/template"
        importPath="/masters/special-final-tpp/import"
        templateFilename="template-pph-final.xlsx"
        onImported={invalidate}
      />

      {/* Modal tambah/ubah */}
      <Modal
        open={formOpen}
        onClose={() => setFormOpen(false)}
        title={editing ? t('specialFinal.editTitle') : t('specialFinal.addTitle')}
        size="lg"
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
                !unitId.trim() ||
                !form.nip.trim() ||
                !form.nama.trim()
              }
            >
              {t('common.save')}
            </button>
          </>
        }
      >
        <div className="grid gap-2 sm:grid-cols-3">
          <label className="block">
            <span className="label">{t('specialFinal.columns.kategori')}</span>
            <select
              value={form.kategori}
              onChange={(event) =>
                setForm({ ...form, kategori: event.target.value as KategoriFinal })
              }
              className="input cursor-pointer"
            >
              {KATEGORI.map((kategori) => (
                <option key={kategori} value={kategori}>
                  {t(`specialFinal.kategori.${kategori}`)}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="label">{t('specialFinal.columns.nip')}</span>
            <input
              value={form.nip}
              onChange={(event) => setForm({ ...form, nip: event.target.value })}
              className="input font-mono-num"
              disabled={Boolean(editing)}
            />
          </label>
          <label className="block">
            <span className="label">{t('specialFinal.columns.nama')}</span>
            <input
              value={form.nama}
              onChange={(event) => setForm({ ...form, nama: event.target.value })}
              className="input"
            />
          </label>
          <label className="block">
            <span className="label">{t('specialFinal.form.jabatanDefinitif')}</span>
            <input
              value={form.jabatan_definitif}
              onChange={(event) => setForm({ ...form, jabatan_definitif: event.target.value })}
              className="input"
            />
          </label>
          <label className="block">
            <span className="label">{t('specialFinal.form.jabatanDirangkap')}</span>
            <input
              value={form.jabatan_dirangkap}
              onChange={(event) => setForm({ ...form, jabatan_dirangkap: event.target.value })}
              className="input"
            />
          </label>
          <label className="block">
            <span className="label">{t('specialFinal.form.tarif')}</span>
            <input
              type="number"
              min={0}
              max={100}
              step="0.01"
              value={form.tarif_pph_final}
              onChange={(event) => setForm({ ...form, tarif_pph_final: event.target.value })}
              className="input font-mono-num"
            />
          </label>
          <label className="block">
            <span className="label">{t('specialFinal.form.tglMulai')}</span>
            <input
              type="date"
              value={form.tgl_mulai}
              onChange={(event) => setForm({ ...form, tgl_mulai: event.target.value })}
              className="input font-mono-num"
            />
          </label>
          <label className="block">
            <span className="label">{t('specialFinal.form.tglSelesai')}</span>
            <input
              type="date"
              value={form.tgl_selesai}
              onChange={(event) => setForm({ ...form, tgl_selesai: event.target.value })}
              className="input font-mono-num"
            />
          </label>
          <label className="block">
            <span className="label">{t('specialFinal.form.potNrb')}</span>
            <input
              type="number"
              min={0}
              step="1"
              value={form.pot_nrb}
              onChange={(event) => setForm({ ...form, pot_nrb: event.target.value })}
              className="input font-mono-num"
            />
          </label>

          <label className="block">
            <span className="label">{t('specialFinal.form.tppBk')}</span>
            <input
              type="number"
              min={0}
              value={form.tpp_bk}
              onChange={(event) => setForm({ ...form, tpp_bk: event.target.value })}
              className="input font-mono-num"
            />
          </label>
          <label className="block">
            <span className="label">{t('specialFinal.form.tppPk')}</span>
            <input
              type="number"
              min={0}
              value={form.tpp_pk}
              onChange={(event) => setForm({ ...form, tpp_pk: event.target.value })}
              className="input font-mono-num"
            />
          </label>
          <label className="block">
            <span className="label">{t('specialFinal.form.tppKk')}</span>
            <input
              type="number"
              min={0}
              value={form.tpp_kk}
              onChange={(event) => setForm({ ...form, tpp_kk: event.target.value })}
              className="input font-mono-num"
            />
          </label>
          <label className="block">
            <span className="label">{t('specialFinal.form.tppKp')}</span>
            <input
              type="number"
              min={0}
              value={form.tpp_kp}
              onChange={(event) => setForm({ ...form, tpp_kp: event.target.value })}
              className="input font-mono-num"
            />
          </label>
          <label className="block">
            <span className="label">{t('specialFinal.form.rekening')}</span>
            <input
              value={form.nomor_rekening}
              onChange={(event) => setForm({ ...form, nomor_rekening: event.target.value })}
              className="input font-mono-num"
            />
          </label>
          <label className="block">
            <span className="label">{t('specialFinal.form.npwp')}</span>
            <input
              value={form.npwp}
              onChange={(event) => setForm({ ...form, npwp: event.target.value })}
              className="input font-mono-num"
            />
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
        title={t('specialFinal.deleteTitle')}
        message={t('specialFinal.deleteMessage', {
          nip: deleteTarget?.nip ?? '',
          nama: deleteTarget?.nama ?? '',
        })}
        isLoading={deleteMutation.isPending}
      />
    </div>
  );
}
