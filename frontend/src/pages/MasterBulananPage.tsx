import { useState } from 'react';

import { useMutation, useQueryClient } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { ImportPanel } from '@/components/master/ImportPanel';
import { LedgerPanel } from '@/components/ledger';
import { Badge } from '@/components/ui/Badge';
import { useToast } from '@/context/ToastContext';
import { api, ApiError } from '@/lib/api';
import { getCurrentPeriod } from '@/lib/tppBesaran';
import { cn } from '@/lib/utils';
import type { MasterImportModule } from '@/types/master';

interface RecipientSyncResult {
  periode: string;
  unit_id: string | null;
  fetched: number;
  created: number;
  updated: number;
  mode: string;
}

const MODULES: MasterImportModule[] = [
  {
    key: 'salaries',
    label: 'Gaji ASN',
    description: 'Gaji pokok, tunjangan, gaji bruto, PPh 21 gaji, dan BPJS PPU gaji.',
    templatePath: '/masters/salaries/template',
    importPath: '/masters/salaries/import',
  },
  {
    key: 'performance',
    label: 'Nilai Kinerja',
    description: 'Nilai kinerja ASN 1–5 (dasar KPT-PRK).',
    templatePath: '/masters/performance/template',
    importPath: '/masters/performance/import',
  },
  {
    key: 'leaves',
    label: 'Cuti ASN',
    description: 'Jenis cuti CT/CS/CAP/CB/CM/CLTN (cuti sakit memotong TPP).',
    templatePath: '/masters/leaves/template',
    importPath: '/masters/leaves/import',
  },
  {
    key: 'disciplinary',
    label: 'Hukuman Disiplin',
    description: 'Tingkat hukuman 1=Ringan, 2=Sedang, 3=Berat (memotong DK).',
    templatePath: '/masters/disciplinary/template',
    importPath: '/masters/disciplinary/import',
  },
  {
    key: 'nrb',
    label: 'Nilai Rataan Bulanan (NRB)',
    description: 'Persentase NRB 0–100 (potongan tambahan PRK bila diaktifkan).',
    templatePath: '/masters/nrb/template',
    importPath: '/masters/nrb/import',
  },
  {
    key: 'period-flags',
    label: 'Daftar Flag Khusus',
    description:
      'Kepala Puskesmas, Korwil, Fungsional 80%, CPNS/PPPK 80%, ASN Dikecualikan, Akhir Periode Pajak.',
    templatePath: '/masters/period-flags/template',
    importPath: '/masters/period-flags/import',
  },
];

/**
 * Hub Import Master Data bulanan (`prd.md` §5.1 & aturan tambahan).
 * Setiap modul menyediakan unduh template `.xlsx` + import massal.
 */
export function MasterBulananPage() {
  const { t } = useTranslation();
  const { toast } = useToast();
  const queryClient = useQueryClient();

  const [activeKey, setActiveKey] = useState(MODULES[0].key);
  const [syncPeriode, setSyncPeriode] = useState(getCurrentPeriod);
  const [syncUnit, setSyncUnit] = useState('');

  const activeModule = MODULES.find((module) => module.key === activeKey) ?? MODULES[0];

  const syncMutation = useMutation({
    mutationFn: () =>
      api.post<RecipientSyncResult>('/masters/recipients/sync-api', {
        periode: syncPeriode,
        unit_id: syncUnit.trim().toUpperCase() || null,
      }),
    onSuccess: (result) => {
      void queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      toast({
        variant: 'success',
        title: t('masterImport.syncDone', { count: result.fetched }),
        description: t('masterImport.syncSummary', {
          created: result.created,
          updated: result.updated,
          mode: result.mode,
        }),
      });
    },
    onError: (error) => {
      toast({
        variant: 'error',
        title: t('toast.error'),
        description: error instanceof ApiError ? error.message : String(error),
      });
    },
  });

  return (
    <div className="space-y-3">
      <div>
        <h1 className="text-page-title text-content-primary">{t('masterImport.title')}</h1>
        <p className="mt-0.5 max-w-3xl text-[12px] leading-relaxed text-content-secondary">
          {t('masterImport.description')}
        </p>
      </div>

      <LedgerPanel
        title={t('masterImport.modulesTitle')}
        actions={<Badge variant="neutral">{t('masterImport.moduleCount', { count: MODULES.length })}</Badge>}
        bodyClassName="p-2"
      >
        <div className="flex flex-wrap gap-1.5" role="tablist">
          {MODULES.map((module) => {
            const active = module.key === activeKey;

            return (
              <button
                key={module.key}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setActiveKey(module.key)}
                className={cn(
                  'rounded-sm border px-2 py-1 text-[11.5px] font-medium transition-colors duration-[120ms]',
                  active
                    ? 'border-accent bg-accent text-white'
                    : 'border-rule bg-surface text-content-secondary hover:bg-surface-alt',
                )}
              >
                {module.label}
              </button>
            );
          })}
        </div>
      </LedgerPanel>

      <ImportPanel
        key={activeModule.key}
        label={activeModule.label}
        description={activeModule.description}
        templatePath={activeModule.templatePath}
        importPath={activeModule.importPath}
        templateFilename={`template-${activeModule.key}.xlsx`}
      />

      <LedgerPanel
        title={t('masterImport.syncTitle')}
        description={t('masterImport.syncDescription')}
        actions={
          <Badge variant="info">
            {t('masterImport.syncMode')}: {syncUnit ? 'OPD' : 'ALL'}
          </Badge>
        }
        bodyClassName="p-3"
      >
        <div className="flex flex-wrap items-end gap-2">
          <label className="block">
            <span className="label">{t('masterImport.syncPeriode')}</span>
            <input
              type="month"
              value={syncPeriode}
              onChange={(event) => setSyncPeriode(event.target.value)}
              className="input h-[30px] w-[140px] font-mono-num"
            />
          </label>
          <label className="block">
            <span className="label">{t('masterImport.syncUnit')}</span>
            <input
              value={syncUnit}
              onChange={(event) => setSyncUnit(event.target.value.toUpperCase())}
              className="input h-[30px] w-[130px] font-mono-num"
              placeholder={t('masterImport.syncUnitPlaceholder')}
            />
          </label>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => syncMutation.mutate()}
            disabled={syncMutation.isPending || !syncPeriode}
          >
            <RefreshCw
              className={cn('h-3.5 w-3.5', syncMutation.isPending && 'animate-spin')}
              aria-hidden="true"
            />
            {t('masterImport.syncButton')}
          </button>
        </div>
      </LedgerPanel>

      <p className="rounded-sm border border-rule bg-surface px-2.5 py-2 text-[11px] leading-relaxed text-content-muted">
        {t('masterImport.note')}
      </p>
    </div>
  );
}
