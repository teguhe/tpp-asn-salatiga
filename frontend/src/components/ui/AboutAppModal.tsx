import { Mail, Send, ShieldCheck, UserRound } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { Modal } from '@/components/ui/Modal';
import { APP_META } from '@/config/app';

interface AboutAppModalProps {
  open: boolean;
  onClose: () => void;
}

/**
 * Modal "Tentang Aplikasi" (design.md §5.5).
 * Menampilkan identitas aplikasi, versi/build, dasar regulasi, dan
 * kredit pengembang (Teguh Prasetyo / teguhe@gmail.com / @teguhe).
 */
export function AboutAppModal({ open, onClose }: AboutAppModalProps) {
  const { t } = useTranslation();

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t('about.title')}
      size="lg"
      footer={
        <button type="button" className="btn" onClick={onClose}>
          {t('about.close')}
        </button>
      }
    >
      <div className="space-y-4">
        {/* Identitas aplikasi */}
        <div className="flex items-start gap-3">
          <img
            src="/favicon.svg"
            alt=""
            className="h-11 w-11 shrink-0 rounded-md border border-rule"
            aria-hidden="true"
          />

          <div className="min-w-0">
            <h3 className="text-[14px] font-bold leading-tight text-content-primary">{APP_META.name}</h3>
            <p className="mt-1 text-[12px] leading-relaxed text-content-secondary">
              {t('about.description')}
            </p>

            <dl className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[11.5px]">
              <div className="flex gap-1.5">
                <dt className="text-content-muted">{t('about.version')}:</dt>
                <dd className="font-mono-num font-medium text-content-primary">v{APP_META.version}</dd>
              </div>
              <div className="flex gap-1.5">
                <dt className="text-content-muted">{t('about.build')}:</dt>
                <dd className="font-mono-num font-medium text-content-primary">{APP_META.build}</dd>
              </div>
            </dl>
          </div>
        </div>

        {/* Dasar regulasi */}
        <section className="rounded-md border border-rule bg-surface-alt p-3">
          <h4 className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.04em] text-content-secondary">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            {t('about.regulations')}
          </h4>

          <ol className="space-y-1.5">
            {APP_META.regulations.map((regulation) => (
              <li key={regulation.code} className="text-[11.5px] leading-snug">
                <span className="font-medium text-content-primary">{regulation.code}</span>
                <span className="text-content-muted"> — {regulation.title}</span>
              </li>
            ))}
          </ol>
        </section>

        {/* Kredit pengembang */}
        <section className="rounded-md border border-rule p-3">
          <h4 className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.04em] text-content-secondary">
            <UserRound className="h-3.5 w-3.5" aria-hidden="true" />
            {t('about.developer')}
          </h4>

          <div className="flex flex-wrap items-center gap-x-5 gap-y-1.5 text-[12px]">
            <span className="font-semibold text-content-primary">👤 {APP_META.developer.name}</span>

            <a
              href={`mailto:${APP_META.developer.email}`}
              className="inline-flex items-center gap-1 text-accent underline-offset-2 hover:underline"
            >
              <Mail className="h-3.5 w-3.5" aria-hidden="true" />
              {APP_META.developer.email}
            </a>

            <a
              href={APP_META.developer.telegramUrl}
              target="_blank"
              rel="noreferrer noopener"
              className="inline-flex items-center gap-1 text-accent underline-offset-2 hover:underline"
            >
              <Send className="h-3.5 w-3.5" aria-hidden="true" />
              {APP_META.developer.telegram}
            </a>
          </div>
        </section>
      </div>
    </Modal>
  );
}
