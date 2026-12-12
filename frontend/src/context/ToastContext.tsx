import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';

import { AlertCircle, AlertTriangle, CheckCircle2, Info, X } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { cn } from '@/lib/utils';

export type ToastVariant = 'success' | 'error' | 'warning' | 'info';

export interface ToastOptions {
  title?: string;
  description?: string;
  variant?: ToastVariant;
  /** Durasi tampil dalam milidetik (default 4500ms sesuai design.md §5.6). */
  duration?: number;
}

interface ToastItem {
  id: string;
  title: string;
  description: string;
  variant: ToastVariant;
  duration: number;
}

interface ToastContextValue {
  toast: (options: ToastOptions) => void;
  dismiss: (id: string) => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

const AUTO_DISMISS_MS = 4500;

const VARIANT_STYLES: Record<ToastVariant, { border: string; icon: string; Icon: typeof Info }> = {
  success: {
    border: 'border-l-[color:var(--color-success)]',
    icon: 'text-[color:var(--color-success)]',
    Icon: CheckCircle2,
  },
  error: {
    border: 'border-l-[color:var(--color-danger)]',
    icon: 'text-[color:var(--color-danger)]',
    Icon: AlertCircle,
  },
  warning: {
    border: 'border-l-[color:var(--color-warning)]',
    icon: 'text-[color:var(--color-warning)]',
    Icon: AlertTriangle,
  },
  info: {
    border: 'border-l-[color:var(--color-info)]',
    icon: 'text-[color:var(--color-info)]',
    Icon: Info,
  },
};

interface ToastCardProps {
  item: ToastItem;
  onDismiss: (id: string) => void;
}

function ToastCard({ item, onDismiss }: ToastCardProps) {
  const { t } = useTranslation();
  const [paused, setPaused] = useState(false);
  const [entered, setEntered] = useState(false);
  const deadlineRef = useRef<number>(Date.now() + item.duration);
  const remainingRef = useRef<number>(item.duration);

  const styles = VARIANT_STYLES[item.variant];
  const Icon = styles.Icon;

  // Animasi masuk (mount).
  useEffect(() => {
    const frame = window.requestAnimationFrame(() => setEntered(true));
    return () => window.cancelAnimationFrame(frame);
  }, []);

  // Timer auto-dismiss; berhenti saat hover, lanjut dengan sisa waktu.
  useEffect(() => {
    if (paused) {
      return;
    }

    const remaining = Math.max(0, deadlineRef.current - Date.now());
    const timer = window.setTimeout(() => onDismiss(item.id), remaining);

    return () => window.clearTimeout(timer);
  }, [paused, item.id, onDismiss]);

  const handleMouseEnter = () => {
    remainingRef.current = Math.max(0, deadlineRef.current - Date.now());
    setPaused(true);
  };

  const handleMouseLeave = () => {
    deadlineRef.current = Date.now() + remainingRef.current;
    setPaused(false);
  };

  return (
    <div
      role="status"
      aria-live="polite"
      onMouseEnter={handleMouseEnter}
      onMouseLeave={handleMouseLeave}
      className={cn(
        'pointer-events-auto flex w-full items-start gap-2 rounded-md border border-l-4 bg-surface px-3 py-2.5 shadow-dropdown transition-all duration-[180ms]',
        styles.border,
        entered ? 'translate-x-0 opacity-100' : 'translate-x-3 opacity-0',
      )}
      style={{ borderTopColor: 'var(--border-default)', borderRightColor: 'var(--border-default)', borderBottomColor: 'var(--border-default)' }}
    >
      <Icon className={cn('mt-0.5 h-4 w-4 shrink-0', styles.icon)} aria-hidden="true" />

      <div className="min-w-0 flex-1">
        <p className="text-[12.5px] font-semibold text-content-primary">{item.title}</p>
        {item.description ? (
          <p className="mt-0.5 text-[11.5px] leading-snug text-content-secondary">{item.description}</p>
        ) : null}
      </div>

      <button
        type="button"
        onClick={() => onDismiss(item.id)}
        aria-label={t('toast.close')}
        className="btn-icon h-6 w-6 shrink-0"
      >
        <X className="h-3.5 w-3.5" aria-hidden="true" />
      </button>
    </div>
  );
}

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const dismiss = useCallback((id: string) => {
    setToasts((current) => current.filter((toastItem) => toastItem.id !== id));
  }, []);

  const toast = useCallback((options: ToastOptions) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;

    setToasts((current) => [
      ...current,
      {
        id,
        title: options.title ?? '',
        description: options.description ?? '',
        variant: options.variant ?? 'info',
        duration: options.duration ?? AUTO_DISMISS_MS,
      },
    ]);
  }, []);

  const value = useMemo<ToastContextValue>(() => ({ toast, dismiss }), [toast, dismiss]);

  return (
    <ToastContext.Provider value={value}>
      {children}

      <div
        className="toast-container pointer-events-none fixed right-4 top-[60px] z-toast flex w-[360px] max-w-[calc(100vw-2rem)] flex-col gap-2"
        aria-label={undefined}
      >
        {toasts.map((item) => (
          <ToastCard key={item.id} item={item} onDismiss={dismiss} />
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  const context = useContext(ToastContext);

  if (!context) {
    throw new Error('useToast harus dipakai di dalam <ToastProvider>.');
  }

  return context;
}
