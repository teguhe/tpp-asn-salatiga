import { useTranslation } from 'react-i18next';

import { MoneyInput } from '@/components/besaran/MoneyInput';
import { formatMoney } from '@/lib/tppBesaran';
import { NOMINAL_FIELDS, type NominalField, type NominalState } from '@/types/tpp-besaran';

interface NominalFieldsEditorProps {
  nominals: NominalState;
  onChange: (field: NominalField, value: number) => void;
  disabled?: boolean;
}

/**
 * Editor 8 komponen besaran (4 reguler + 4 tambahan) beserta total.
 * Dipakai bersama oleh ketiga form jenis jabatan.
 */
export function NominalFieldsEditor({
  nominals,
  onChange,
  disabled = false,
}: NominalFieldsEditorProps) {
  const { t } = useTranslation();
  const total = NOMINAL_FIELDS.reduce((sum, field) => sum + nominals[field], 0);

  return (
    <div className="space-y-3">
      <fieldset className="rounded-md border border-rule p-2.5">
        <legend className="px-1 text-[11px] font-semibold uppercase tracking-[0.04em] text-content-secondary">
          {t('besaran.form.reguler')}
        </legend>

        <div className="grid gap-2 sm:grid-cols-2">
          {NOMINAL_FIELDS.slice(0, 4).map((field) => (
            <label key={field} className="block">
              <span className="label">{t(`besaran.columns.${field}`)}</span>
              <MoneyInput
                value={nominals[field]}
                onChange={(value) => onChange(field, value)}
                ariaLabel={t(`besaran.columns.${field}`)}
                disabled={disabled}
              />
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset className="rounded-md border border-rule p-2.5">
        <legend className="px-1 text-[11px] font-semibold uppercase tracking-[0.04em] text-content-secondary">
          {t('besaran.form.tambahan')}
        </legend>

        <div className="grid gap-2 sm:grid-cols-2">
          {NOMINAL_FIELDS.slice(4).map((field) => (
            <label key={field} className="block">
              <span className="label">{t(`besaran.columns.${field}`)}</span>
              <MoneyInput
                value={nominals[field]}
                onChange={(value) => onChange(field, value)}
                ariaLabel={t(`besaran.columns.${field}`)}
                disabled={disabled}
              />
            </label>
          ))}
        </div>
      </fieldset>

      <div className="flex items-center justify-between rounded-md border border-rule-strong bg-surface-alt px-2.5 py-1.5">
        <span className="text-[11px] font-semibold uppercase tracking-[0.04em] text-content-secondary">
          {t('besaran.columns.total')}
        </span>
        <span className="font-mono-num text-[13px] font-bold text-content-primary">
          Rp {formatMoney(total)}
        </span>
      </div>
    </div>
  );
}
