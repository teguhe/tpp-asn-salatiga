import { useRef, useState } from 'react';

import { Download, FileSpreadsheet, Loader2, Upload } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { Badge } from '@/components/ui/Badge';
import { useToast } from '@/context/ToastContext';
import { uploadFile } from '@/lib/api';
import { downloadFile } from '@/lib/download';
import { cn } from '@/lib/utils';
import type { ImportSummary } from '@/types/master';

interface ImportPanelProps {
  /** Label modul (header). */
  label: string;
  description: string;
  /** Path unduhan template (mis. `/masters/ptkp/template`). */
  templatePath: string;
  /** Path endpoints import (mis. `/masters/ptkp/import?tahun=2026`). */
  importPath: string;
  /** Nama berkas cadangan saat unduh template. */
  templateFilename: string;
  /** Ekstensi berkas yang diterima (default `.xlsx,.xls`). */
  accept?: string;
  onImported?: () => void;
  className?: string;
}

/**
 * Panel import generik: unduh template `.xlsx`, unggah, dan tampilkan
 * ringkasan hasil (dibuat/diperbarui/dilewati) beserta daftar error baris.
 */
export function ImportPanel({
  label,
  description,
  templatePath,
  importPath,
  templateFilename,
  accept = '.xlsx,.xls',
  onImported,
  className,
}: ImportPanelProps) {
  const { t } = useTranslation();
  const { toast } = useToast();
  const inputRef = useRef<HTMLInputElement | null>(null);

  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<ImportSummary | null>(null);

  const handleDownloadTemplate = async () => {
    setBusy(true);

    try {
      await downloadFile(templatePath, templateFilename);
    } catch (error) {
      toast({
        variant: 'error',
        title: t('toast.error'),
        description: error instanceof Error ? error.message : String(error),
      });
    } finally {
      setBusy(false);
    }
  };

  const handleUpload = async (file: File) => {
    setBusy(true);
    setResult(null);

    try {
      const summary = await uploadFile<ImportSummary>(importPath, file);
      setResult(summary);
      onImported?.();
      toast({
        variant: summary.skipped > 0 ? 'warning' : 'success',
        title: t('masterImport.resultTitle'),
        description: t('masterImport.resultSummary', {
          created: summary.created,
          updated: summary.updated,
          skipped: summary.skipped,
        }),
      });
    } catch (error) {
      toast({
        variant: 'error',
        title: t('toast.error'),
        description: error instanceof Error ? error.message : String(error),
      });
    } finally {
      setBusy(false);

      if (inputRef.current) {
        inputRef.current.value = '';
      }
    }
  };

  return (
    <section className={cn('rounded-md border border-rule bg-surface p-3', className)}>
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <h3 className="text-panel-title text-content-primary">{label}</h3>
          <p className="mt-0.5 text-[11.5px] leading-relaxed text-content-muted">{description}</p>
        </div>
        <FileSpreadsheet className="h-4 w-4 shrink-0 text-content-muted" aria-hidden="true" />
      </div>

      <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
        <button
          type="button"
          className="btn"
          onClick={() => void handleDownloadTemplate()}
          disabled={busy}
        >
          <Download className="h-3.5 w-3.5" aria-hidden="true" />
          {t('masterImport.downloadTemplate')}
        </button>

        <label className="btn cursor-pointer">
          <Upload className="h-3.5 w-3.5" aria-hidden="true" />
          {t('masterImport.chooseFile')}
          <input
            ref={inputRef}
            type="file"
            accept={accept}
            className="hidden"
            data-testid={TestIds.importFileInput}
            disabled={busy}
            onChange={(event) => {
              const file = event.target.files?.[0];

              if (file) {
                void handleUpload(file);
              }
            }}
          />
        </label>

        {busy ? (
          <span className="inline-flex items-center gap-1 text-[11px] text-content-muted">
            <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" />
            {t('masterImport.processing')}
          </span>
        ) : null}
      </div>

      {result ? (
        <div className="mt-2.5 rounded-sm border border-rule bg-surface-alt/60 p-2">
          <div className="flex flex-wrap items-center gap-1.5 text-[11.5px]">
            <Badge variant="success">
              {t('masterImport.created')}: {result.created}
            </Badge>
            <Badge variant="info">
              {t('masterImport.updated')}: {result.updated}
            </Badge>
            <Badge variant={result.skipped > 0 ? 'warning' : 'neutral'}>
              {t('masterImport.skipped')}: {result.skipped}
            </Badge>
          </div>

          {result.errors.length > 0 ? (
            <ul className="mt-1.5 max-h-28 space-y-0.5 overflow-auto text-[11px] text-content-secondary">
              {result.errors.map((error) => (
                <li key={`${error.row}-${error.column}-${error.message}`}>
                  <span className="font-mono-num">#{error.row}</span> · {error.column}:{' '}
                  {error.message}
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}

const TestIds = {
  importFileInput: 'master-import-file-input',
} as const;
