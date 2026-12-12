import { useEffect, useId, useRef, type ReactNode } from 'react';
import { createPortal } from 'react-dom';

import { X } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { cn } from '@/lib/utils';

export type ModalSize = 'sm' | 'md' | 'lg' | 'xl';

const SIZE_STYLES: Record<ModalSize, string> = {
  sm: 'max-w-sm',
  md: 'max-w-lg',
  lg: 'max-w-2xl',
  xl: 'max-w-4xl',
};

interface ModalProps {
  open: boolean;
  onClose: () => void;
  title: string;
  description?: string;
  children?: ReactNode;
  footer?: ReactNode;
  size?: ModalSize;
  /** Sembunyikan tombol tutup di kanan atas (mis. saat proses berjalan). */
  hideCloseButton?: boolean;
  /** Tutup modal saat klik backdrop (default `true`). */
  closeOnBackdrop?: boolean;
  className?: string;
}

/**
 * Modal dasar dengan backdrop, fokus awal, dan penutupan via `Escape`.
 * Radius `6px` (`--radius-md`) dan elevasi halus sesuai design.md §1.
 */
export function Modal({
  open,
  onClose,
  title,
  description,
  children,
  footer,
  size = 'md',
  hideCloseButton = false,
  closeOnBackdrop = true,
  className,
}: ModalProps) {
  const { t } = useTranslation();
  const titleId = useId();
  const descriptionId = useId();
  const panelRef = useRef<HTMLDivElement | null>(null);
  const previouslyFocusedRef = useRef<HTMLElement | null>(null);

  // Kunci scroll body & simpan fokus sebelumnya.
  useEffect(() => {
    if (!open) {
      return;
    }

    previouslyFocusedRef.current = document.activeElement as HTMLElement | null;
    const originalOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';

    const frame = window.requestAnimationFrame(() => {
      panelRef.current?.focus();
    });

    return () => {
      window.cancelAnimationFrame(frame);
      document.body.style.overflow = originalOverflow;
      previouslyFocusedRef.current?.focus?.();
    };
  }, [open]);

  // Tutup dengan Escape.
  useEffect(() => {
    if (!open) {
      return;
    }

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.stopPropagation();
        onClose();
      }
    };

    document.addEventListener('keydown', handleKeyDown);

    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [open, onClose]);

  if (!open || typeof document === 'undefined') {
    return null;
  }

  return createPortal(
    <div
      className="fixed inset-0 z-modal flex items-start justify-center overflow-y-auto p-4 pt-[8vh]"
      role="presentation"
      onMouseDown={(event) => {
        if (closeOnBackdrop && event.target === event.currentTarget) {
          onClose();
        }
      }}
    >
      {/* Backdrop */}
      <div className="fixed inset-0 bg-black/50 backdrop-blur-[1px]" aria-hidden="true" />

      {/* Panel */}
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={description ? descriptionId : undefined}
        tabIndex={-1}
        className={cn(
          'relative z-10 w-full rounded-md border border-rule bg-surface shadow-modal outline-none',
          SIZE_STYLES[size],
          className,
        )}
      >
        {/* Header */}
        <div className="flex items-start justify-between gap-3 border-b border-rule bg-surface-alt px-3.5 py-2.5">
          <div className="min-w-0">
            <h2 id={titleId} className="text-panel-title text-content-primary">
              {title}
            </h2>
            {description ? (
              <p id={descriptionId} className="mt-0.5 text-[11.5px] leading-snug text-content-muted">
                {description}
              </p>
            ) : null}
          </div>

          {hideCloseButton ? null : (
            <button type="button" onClick={onClose} className="btn-icon -mr-1 h-7 w-7" aria-label={t('common.close')}>
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          )}
        </div>

        {/* Body */}
        {children ? <div className="px-3.5 py-3">{children}</div> : null}

        {/* Footer */}
        {footer ? (
          <div className="flex items-center justify-end gap-2 border-t border-rule bg-surface-alt px-3.5 py-2.5">
            {footer}
          </div>
        ) : null}
      </div>
    </div>,
    document.body,
  );
}
