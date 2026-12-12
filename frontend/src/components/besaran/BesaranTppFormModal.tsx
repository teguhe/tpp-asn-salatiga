import { useEffect, useState } from 'react';

import { Loader2, Plus } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { MoneyInput } from '@/components/besaran/MoneyInput';
import { Modal } from '@/components/ui/Modal';
import { formatMoney, JENIS_JABATAN_LABEL } from '@/lib/tppBesaran';
import { NOMINAL_FIELDS, type JenisJabatan, type NominalField, type TppBesaranPayload } from '@/types/tpp-besaran';

interface BesaranTppFormModalProps {
  open: boolean;
  onClose: () => void;
  periode: string;
  jenisJabatan: JenisJabatan;
  isSaving: boolean;
  onSubmit: (payload: TppBesaranPayload) => void;
}

type NominalState = Record<NominalField, number>;

const EMPTY_NOMINALS: NominalState = {
  beban_kerja: 0,
  prestasi_kerja: 0,
  kondisi_kerja: 0,
  kelangkaan_profesi: 0,
  tambahan_beban_kerja: 0,
  tambahan_prestasi_kerja: 0,
  tambahan_kondisi_kerja: 0,
  tambahan_kelangkaan_profesi: 0,
};

/**
 * Modal tambah satu baris besaran TPP (4 komponen reguler + 4 tambahan).
 */
export function BesaranTppFormModal({
  open,
  onClose,
  periode,
  jenisJabatan,
  isSaving,
  onSubmit,
}: BesaranTppFormModalProps) {
  const { t } = useTranslation();
  const [kodeOpd, setKodeOpd] = useState('');
  const [kodeUnit, setKodeUnit] = useState('');
  const [kodeJabatan, setKodeJabatan] = useState('');
  const [nominals, setNominals] = useState<NominalState>(EMPTY_NOMINALS);

  useEffect(() => {
    if (open) {
      setKodeOpd('');
      setKodeUnit('');
      setKodeJabatan('');
      setNominals(EMPTY_NOMINALS);
    }
  }, [open]);

  const total = NOMINAL_FIELDS.reduce((sum, field) => sum + nominals[field], 0);
  const isValid = kodeOpd.trim() !== '' && kodeUnit.trim() !== '' && kodeJabatan.trim() !== '';

  const handleSubmit = () => {
    if (!isValid || isSaving) {
      return;
    }

    onSubmit({
      periode,
      kode_opd: kodeOpd.trim().toUpperCase(),
      kode_unit: kodeUnit.trim().toUpperCase(),
      kode_jabatan: kodeJabatan.trim().toUpperCase(),
      jenis_jabatan: jenisJabatan,
      ...Object.fromEntries(
        NOMINAL_FIELDS.map((field) => [field, String(nominals[field])]),
      ),
    } as TppBesaranPayload);
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t('besaran.form.titleCreate', { jenis: JENIS_JABATAN_LABEL[jenisJabatan] })}
      description={`${t('besaran.periode')}: ${periode}`}
      size="lg"
      hideCloseButton={isSaving}
      footer={
        <>
          <button type="button" className="btn" onClick={onClose} disabled={isSaving}>
            {t('common.cancel')}
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={handleSubmit}
            disabled={!isValid || isSaving}
          >
            {isSaving ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            {t('besaran.form.save')}
          </button>
        </>
      }
    >
      <div className="space-y-3">
        {/* Identitas */}
        <div className="grid gap-2 sm:grid-cols-3">
          <label className="block">
            <span className="label">{t('besaran.form.kodeOpd')}</span>
            <input
              value={kodeOpd}
              onChange={(event) => setKodeOpd(event.target.value.toUpperCase())}
              className="input"
              placeholder="DINKES"
              maxLength={50}
              autoComplete="off"
            />
          </label>

          <label className="block">
            <span className="label">{t('besaran.form.kodeUnit')}</span>
            <input
              value={kodeUnit}
              onChange={(event) => setKodeUnit(event.target.value.toUpperCase())}
              className="input"
              placeholder="PUSKESMAS-01"
              maxLength={50}
              autoComplete="off"
            />
          </label>

          <label className="block">
            <span className="label">{t('besaran.form.kodeJabatan')}</span>
            <input
              value={kodeJabatan}
              onChange={(event) => setKodeJabatan(event.target.value.toUpperCase())}
              className="input"
              placeholder="KABID-01"
              maxLength={50}
              autoComplete="off"
            />
          </label>
        </div>

        {/* Komponen reguler */}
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
                  onChange={(value) =>
                    setNominals((previous) => ({ ...previous, [field]: value }))
                  }
                  ariaLabel={t(`besaran.columns.${field}`)}
                  disabled={isSaving}
                />
              </label>
            ))}
          </div>
        </fieldset>

        {/* Komponen tambahan */}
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
                  onChange={(value) =>
                    setNominals((previous) => ({ ...previous, [field]: value }))
                  }
                  ariaLabel={t(`besaran.columns.${field}`)}
                  disabled={isSaving}
                />
              </label>
            ))}
          </div>
        </fieldset>

        {/* Total */}
        <div className="flex items-center justify-between rounded-md border border-rule-strong bg-surface-alt px-2.5 py-1.5">
          <span className="text-[11px] font-semibold uppercase tracking-[0.04em] text-content-secondary">
            {t('besaran.columns.total')}
          </span>
          <span className="font-mono-num text-[13px] font-bold text-content-primary">
            Rp {formatMoney(total)}
          </span>
        </div>
      </div>
    </Modal>
  );
}
