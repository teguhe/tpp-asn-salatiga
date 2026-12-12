import { JabatanBesaranForm } from '@/components/besaran/JabatanBesaranForm';
import type { TppBesaranPayload } from '@/types/tpp-besaran';

interface FungsionalBesaranFormProps {
  open: boolean;
  onClose: () => void;
  periode: string;
  isSaving: boolean;
  onSubmit: (payload: TppBesaranPayload) => void;
}

/**
 * Form besaran **FUNGSIONAL** (kode jabatan terpisah dari unit kerja).
 */
export function FungsionalBesaranForm(props: FungsionalBesaranFormProps) {
  return <JabatanBesaranForm {...props} jenisJabatan="FUNGSIONAL" />;
}
