import { JabatanBesaranForm } from '@/components/besaran/JabatanBesaranForm';
import type { TppBesaranPayload } from '@/types/tpp-besaran';

interface PelaksanaBesaranFormProps {
  open: boolean;
  onClose: () => void;
  periode: string;
  isSaving: boolean;
  onSubmit: (payload: TppBesaranPayload) => void;
}

/**
 * Form besaran **PELAKSANA** (kode jabatan terpisah dari unit kerja).
 */
export function PelaksanaBesaranForm(props: PelaksanaBesaranFormProps) {
  return <JabatanBesaranForm {...props} jenisJabatan="PELAKSANA" />;
}
