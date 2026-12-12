import { useEffect, useState } from 'react';

import { Loader2, Plus } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { NominalFieldsEditor } from '@/components/besaran/NominalFieldsEditor';
import { useMasterUnits } from '@/components/besaran/useMasterUnits';
import { Modal } from '@/components/ui/Modal';
import { deriveStructuralJabatan, EMPTY_NOMINALS, JENIS_JABATAN_LABEL } from '@/lib/tppBesaran';
import { NOMINAL_FIELDS, type NominalState, type TppBesaranPayload } from '@/types/tpp-besaran';

interface StrukturalBesaranFormProps {
  open: boolean;
  onClose: () => void;
  periode: string;
  isSaving: boolean;
  onSubmit: (payload: TppBesaranPayload) => void;
}

/**
 * Form khusus besaran **STRUKTURAL**.
 *
 * Jabatan struktural melekat pada unit posisi: pengguna memilih induk OPD
 * lalu unit, nama unit/jabatan terisi otomatis (bisa disunting), dan
 * `jabatan_id` otomatis sama dengan `unit_id`.
 */
export function StrukturalBesaranForm({
  open,
  onClose,
  periode,
  isSaving,
  onSubmit,
}: StrukturalBesaranFormProps) {
  const { t } = useTranslation();
  const { indukOptions, unitsFor, isLoading, isError } = useMasterUnits(open);

  const [indukId, setIndukId] = useState('');
  const [unitId, setUnitId] = useState('');
  const [namaUnit, setNamaUnit] = useState('');
  const [namaJabatan, setNamaJabatan] = useState('');
  const [nominals, setNominals] = useState<NominalState>(EMPTY_NOMINALS);

  useEffect(() => {
    if (open) {
      setIndukId('');
      setUnitId('');
      setNamaUnit('');
      setNamaJabatan('');
      setNominals(EMPTY_NOMINALS);
    }
  }, [open]);

  const unitOptions = indukId ? unitsFor(indukId) : [];
  const isValid = indukId !== '' && unitId !== '' && namaJabatan.trim() !== '' && !isSaving;

  const handleIndukChange = (value: string) => {
    setIndukId(value);
    setUnitId('');
    setNamaUnit('');
    setNamaJabatan('');
  };

  const handleUnitChange = (value: string) => {
    setUnitId(value);
    const selected = unitOptions.find((unit) => unit.unit_id === value);

    if (selected) {
      setNamaUnit(selected.nama_unit);
      setNamaJabatan(deriveStructuralJabatan(selected.nama_unit));
    }
  };

  const handleSubmit = () => {
    if (!isValid) {
      return;
    }

    onSubmit({
      periode,
      induk_id: indukId,
      unit_id: unitId,
      jabatan_id: unitId,
      jenis_jabatan: 'STRUKTURAL',
      nama_unit: namaUnit.trim() || null,
      nama_jabatan: namaJabatan.trim() || null,
      ...Object.fromEntries(NOMINAL_FIELDS.map((field) => [field, String(nominals[field])])),
    } as TppBesaranPayload);
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t('besaran.form.titleCreate', { jenis: JENIS_JABATAN_LABEL.STRUKTURAL })}
      description={`${t('besaran.periode')}: ${periode} · ${t('besaran.form.strukturalHint')}`}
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
            disabled={!isValid}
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
        <div className="grid gap-2 sm:grid-cols-2">
          <label className="block">
            <span className="label">{t('besaran.form.indukId')}</span>
            <select
              value={indukId}
              onChange={(event) => handleIndukChange(event.target.value)}
              className="input h-[30px]"
              disabled={isLoading || isError}
            >
              <option value="">{t('besaran.form.selectInduk')}</option>
              {indukOptions.map((option) => (
                <option key={option.indukId} value={option.indukId}>
                  {option.indukId} — {option.namaUnit}
                </option>
              ))}
            </select>
          </label>

          <label className="block">
            <span className="label">{t('besaran.form.unitId')}</span>
            <select
              value={unitId}
              onChange={(event) => handleUnitChange(event.target.value)}
              className="input h-[30px]"
              disabled={!indukId || isLoading}
            >
              <option value="">{t('besaran.form.selectUnit')}</option>
              {unitOptions.map((unit) => (
                <option key={unit.unit_id} value={unit.unit_id}>
                  {unit.unit_id} — {unit.nama_unit}
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className="grid gap-2 sm:grid-cols-2">
          <label className="block">
            <span className="label">{t('besaran.form.namaUnit')}</span>
            <input
              value={namaUnit}
              onChange={(event) => setNamaUnit(event.target.value)}
              className="input"
              maxLength={200}
              autoComplete="off"
              placeholder={t('besaran.form.namaUnitPlaceholder')}
            />
          </label>

          <label className="block">
            <span className="label">{t('besaran.form.namaJabatan')}</span>
            <input
              value={namaJabatan}
              onChange={(event) => setNamaJabatan(event.target.value)}
              className="input"
              maxLength={200}
              autoComplete="off"
              placeholder={t('besaran.form.namaJabatanPlaceholder')}
            />
          </label>
        </div>

        <p className="rounded-sm border border-rule bg-surface-alt/60 px-2 py-1.5 text-[11px] text-content-muted">
          {t('besaran.form.jabatanIdAuto', { unitId: unitId || '—' })}
        </p>

        <NominalFieldsEditor
          nominals={nominals}
          onChange={(field, value) =>
            setNominals((previous) => ({ ...previous, [field]: value }))
          }
          disabled={isSaving}
        />
      </div>
    </Modal>
  );
}
