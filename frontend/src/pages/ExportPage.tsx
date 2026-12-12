import { useState } from 'react';

import { FileDown, FileSpreadsheet, FileText, Info } from 'lucide-react';
import { useTranslation } from 'react-i18next';
import { Link } from 'react-router-dom';

import { LedgerPanel } from '@/components/ledger';
import { Badge } from '@/components/ui/Badge';
import { useToast } from '@/context/ToastContext';
import { buildQueryString } from '@/lib/api';
import { downloadFile } from '@/lib/download';
import { getCurrentPeriod } from '@/lib/tppBesaran';
import { cn } from '@/lib/utils';

interface ExportCardProps {
  title: string;
  description: string;
  filename: string;
  path: string;
  icon: typeof FileDown;
  disabled: boolean;
  downloading: boolean;
  onDownload: (path: string, filename: string) => void;
}

function ExportCard({
  title,
  description,
  filename,
  path,
  icon: Icon,
  disabled,
  downloading,
  onDownload,
}: ExportCardProps) {
  return (
    <div className="flex items-start justify-between gap-2 rounded-md border border-rule bg-surface px-3 py-2.5">
      <div className="min-w-0">
        <div className="flex items-center gap-1.5">
          <Icon className="h-4 w-4 text-content-muted" aria-hidden="true" />
          <h3 className="text-panel-title text-content-primary">{title}</h3>
        </div>
        <p className="mt-0.5 text-[11.5px] leading-relaxed text-content-muted">{description}</p>
        <p className="mt-1 font-mono-num text-[10.5px] text-content-muted">{filename}</p>
      </div>
      <button
        type="button"
        className="btn shrink-0"
        onClick={() => onDownload(path, filename)}
        disabled={disabled || downloading}
      >
        <FileDown className={cn('h-3.5 w-3.5', downloading && 'animate-pulse')} aria-hidden="true" />
        {filename.endsWith('.pdf') ? 'PDF' : 'XLSX'}
      </button>
    </div>
  );
}

/**
 * Export Data (`prd.md` §5.5): TPP Bruto, Disiplin Kinerja (.xlsx/.pdf),
 * dan Lampiran C.1. Lampiran B.1–B.6 per pengajuan ada di halaman Detail.
 */
export function ExportPage() {
  const { t } = useTranslation();
  const { toast } = useToast();

  const [periode, setPeriode] = useState(getCurrentPeriod);
  const [unitId, setUnitId] = useState('');
  const [downloading, setDownloading] = useState(false);

  const scopeUnit = unitId.trim().toUpperCase();
  const query = (extra: Record<string, string | undefined>) =>
    buildQueryString({ periode, unit_id: scopeUnit || undefined, ...extra });

  const handleDownload = async (path: string, filename: string) => {
    setDownloading(true);

    try {
      await downloadFile(path, filename);
      toast({ variant: 'success', title: t('exportData.downloaded') });
    } catch (error) {
      toast({
        variant: 'error',
        title: t('toast.error'),
        description: error instanceof Error ? error.message : String(error),
      });
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-page-title text-content-primary">{t('exportData.title')}</h1>
          <p className="mt-0.5 max-w-3xl text-[12px] leading-relaxed text-content-secondary">
            {t('exportData.description')}
          </p>
        </div>

        <div className="flex flex-wrap items-end gap-2">
          <label className="block">
            <span className="label">{t('exportData.periode')}</span>
            <input
              type="month"
              value={periode}
              onChange={(event) => setPeriode(event.target.value)}
              className="input h-[30px] w-[140px] font-mono-num"
            />
          </label>
          <label className="block">
            <span className="label">{t('exportData.unitId')}</span>
            <input
              value={unitId}
              onChange={(event) => setUnitId(event.target.value.toUpperCase())}
              className="input h-[30px] w-[140px] font-mono-num"
              placeholder={t('exportData.unitPlaceholder')}
            />
          </label>
        </div>
      </div>

      <LedgerPanel
        title={t('exportData.panelTitle')}
        description={t('exportData.panelDescription')}
        actions={<Badge variant="neutral">{periode}</Badge>}
        bodyClassName="p-3"
      >
        <div className="grid gap-2 md:grid-cols-2">
          <ExportCard
            title={t('exportData.tppBrutoTitle')}
            description={t('exportData.tppBrutoDescription')}
            filename={`TPP-Bruto-${scopeUnit || 'SEMUA'}-${periode}.xlsx`}
            path={`/exports/bruto-xlsx${query({})}`}
            icon={FileSpreadsheet}
            disabled={false}
            downloading={downloading}
            onDownload={(path, filename) => void handleDownload(path, filename)}
          />
          <ExportCard
            title={t('exportData.disiplinXlsxTitle')}
            description={t('exportData.disiplinXlsxDescription')}
            filename={`Disiplin-Kinerja-${scopeUnit || 'SEMUA'}-${periode}.xlsx`}
            path={`/exports/disiplin${query({ format: 'xlsx' })}`}
            icon={FileSpreadsheet}
            disabled={false}
            downloading={downloading}
            onDownload={(path, filename) => void handleDownload(path, filename)}
          />
          <ExportCard
            title={t('exportData.disiplinPdfTitle')}
            description={t('exportData.disiplinPdfDescription')}
            filename={`Disiplin-Kinerja-${scopeUnit || 'SEMUA'}-${periode}.pdf`}
            path={`/exports/disiplin${query({ format: 'pdf' })}`}
            icon={FileText}
            disabled={false}
            downloading={downloading}
            onDownload={(path, filename) => void handleDownload(path, filename)}
          />
          <ExportCard
            title={t('exportData.c1Title')}
            description={t('exportData.c1Description')}
            filename={`Lampiran-C1-${scopeUnit || 'SEMUA'}-${periode}.pdf`}
            path={`/exports/special-final${query({ format: 'pdf' })}`}
            icon={FileText}
            disabled={!scopeUnit}
            downloading={downloading}
            onDownload={(path, filename) => void handleDownload(path, filename)}
          />
        </div>

        <div className="mt-3 flex items-start gap-1.5 rounded-sm border border-rule bg-surface-alt/60 px-2.5 py-2 text-[11px] leading-relaxed text-content-muted">
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <p>
            {t('exportData.note')}{' '}
            <Link className="underline" to="/proses/pengajuan">
              {t('exportData.noteLink')}
            </Link>
          </p>
        </div>
      </LedgerPanel>
    </div>
  );
}
