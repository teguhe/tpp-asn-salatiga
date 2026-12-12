import { AlertTriangle, Loader2 } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { Modal } from '@/components/ui/Modal';
import { cn } from '@/lib/utils';

interface DestructiveConfirmModalProps {
  open: boolean;
  onClose: () => void;
  onConfirm: () => void;
  /** Judul aksi, mis. "Batalkan Penetapan Pencairan". */
  title: string;
  /** Konsekuensi spesifik yang akan terjadi. */
  message: string;
  /** Label tombol konfirmasi (default: "Ya, Lanjutkan"). */
  confirmLabel?: string;
  /** Label tombol batal (default: "Batal"). */
  cancelLabel?: string;
  isLoading?: boolean;
  className?: string;
}

/**
 * Modal konfirmasi destruktif (design.md §5.6).
 * Header peringatan tegas, tombol Batal netral di kiri, dan tombol
 * konfirmasi merah solid (`#DC2626`) di kanan.
 */
export function DestructiveConfirmModal({
  open,
  onClose,
  onConfirm,
  title,
  message,
  confirmLabel,
  cancelLabel,
  isLoading = false,
  className,
}: DestructiveConfirmModalProps) {
  const { t } = useTranslation();

  return (
    <Modal
      open={open}
      onClose={isLoading ? () => undefined : onClose}
      title={t('destructive.title')}
      size="sm"
      closeOnBackdrop={!isLoading}
      hideCloseButton={isLoading}
      className={className}
      footer={
        <>
          <button type="button" className="btn" onClick={onClose} disabled={isLoading}>
            {cancelLabel ?? t('destructive.cancel')}
          </button>
          <button type="button" className="btn btn-danger" onClick={onConfirm} disabled={isLoading}>
            {isLoading ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : null}
            {confirmLabel ?? t('destructive.confirm')}
          </button>
        </>
      }
    >
      <div className="flex gap-3">
        <div
          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full"
          style={{ backgroundColor: 'var(--color-danger-bg)' }}
        >
          <AlertTriangle className="h-4.5 w-4.5" style={{ color: 'var(--color-danger)' }} aria-hidden="true" />
        </div>

        <div className="min-w-0">
          <p className={cn('text-[13px] font-semibold text-content-primary')}>{title}</p>
          <p className="mt-1 text-[12px] leading-relaxed text-content-secondary">{message}</p>
          <p className="mt-2 text-[11px] font-medium" style={{ color: 'var(--color-danger)' }}>
            {t('destructive.message')}
          </p>
        </div>
      </div>
    </Modal>
  );
}
