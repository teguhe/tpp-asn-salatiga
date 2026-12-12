import { useEffect, useState } from 'react';

import { Loader2, Plus } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { NominalFieldsEditor } from '@/components/besaran/NominalFieldsEditor';
import { useMasterUnits } from '@/components/besaran/useMasterUnits';
import { Modal } from '@/components/ui/Modal';
import { EMPTY_NOMINALS, JENIS_JABATAN_LABEL } from '@/lib/tppBesaran';
import {
  NOMINAL_FIELDS,
  type JenisJabatan,
  type NominalState,
  type TppBesaranPayload,
} from '@/types/tpp-besaran';

interface JabatanBesaranFormProps {
  open: boolean;
  onClose: () => void;
  periode: string;
  jenisJabatan: Extract<JenisJabatan, 'FUNGSIONAL' | 'PELAKSANA'>;
  isSaving: boolean;
  onSubmit: (payload: TppBesaranPayload) => void;
}

/**
 * Form besaran berbasis **kode jabatan** (dipakai FUNGSIONAL & PELAKSANA).
 *
 * Jabatan fungsional/pelaksana tidak melekat pada satu unit posisi,
 * sehingga `jabatan_id` diisi terpisah dari `unit_id`.
 */
export function JabatanBesaranForm({
  open,
  onClose,
  periode,
  jenisJabatan,
  isSaving,
  onSubmit,
}: JabatanBesaranFormProps) {
  const { t } = useTranslation();
  const { indukOptions, unitsFor, isLoading } = useMasterUnits(open);

  const [indukId, setIndukId] = useState('');
  const [unitId, setUnitId] = useState('');
  const [jabatanId, setJabatanId] = useState('');
  const [namaUnit, setNamaUnit] = useState('');
  const [namaJabatan, setNamaJabatan] = useState('');
  const [nominals, setNominals] = useState<NominalState>(EMPTY_NOMINALS);

  useEffect(() => {
    if (open) {
      setIndukId('');
      setUnitId('');
      setJabatanId('');
      setNamaUnit('');
      setNamaJabatan('');
      setNominals(EMPTY_NOMINALS);
    }
  }, [open]);

  const unitOptions = indukId ? unitsFor(indukId) : [];
  const isValid =
    indukId !== '' &&
    unitId !== '' &&
    jabatanId.trim() !== '' &&
    namaJabatan.trim() !== '' &&
    !isSaving;

  const handleIndukChange = (value: string) => {
    setIndukId(value);
    setUnitId('');
  };

  const handleUnitChange = (value: string) => {
    setUnitId(value);
    const selected = unitOptions.find((unit) => unit.unit_id === value);

    if (selected) {
      setNamaUnit(selected.nama_unit);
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
      jabatan_id: jabatanId.trim().toUpperCase(),
      jenis_jabatan: jenisJabatan,
      nama_unit: namaUnit.trim() || null,
      nama_jabatan: namaJabatan.trim() || null,
      ...Object.fromEntries(NOMINAL_FIELDS.map((field) => [field, String(nominals[field])])),
    } as TppBesaranPayload);
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t('besaran.form.titleCreate', { jenis: JENIS_JABATAN_LABEL[jenisJabatan] })}
      description={`${t('besaran.periode')}: ${periode} · ${t('besaran.form.jabatanHint')}`}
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
              disabled={isLoading}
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

          <label className="block">
            <span className="label">{t('besaran.form.jabatanId')}</span>
            <input
              value={jabatanId}
              onChange={(event) => setJabatanId(event.target.value.toUpperCase())}
              className="input"
              placeholder="JF-ANALIS-MUDA"
              maxLength={50}
              autoComplete="off"
            />
          </label>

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
        </div>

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
