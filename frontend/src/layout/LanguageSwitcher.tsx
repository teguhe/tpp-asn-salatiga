import { useTranslation } from 'react-i18next';

import { persistLanguage, SUPPORTED_LANGUAGES, type AppLanguage } from '@/i18n';
import { cn } from '@/lib/utils';

const LABELS: Record<AppLanguage, string> = {
  id: 'ID',
  en: 'EN',
};

interface LanguageSwitcherProps {
  className?: string;
}

/**
 * Switch Bahasa ID | EN (design.md §4.1 & §5.4).
 * Pilihan disimpan ke `localStorage` agar bertahan antar sesi.
 */
export function LanguageSwitcher({ className }: LanguageSwitcherProps) {
  const { i18n, t } = useTranslation();
  const current = (i18n.resolvedLanguage ?? i18n.language ?? 'id') as AppLanguage;

  const handleChange = (language: AppLanguage) => {
    if (language === current) {
      return;
    }

    void i18n.changeLanguage(language);
    persistLanguage(language);
  };

  return (
    <div
      className={cn('flex items-center rounded-sm border border-rule bg-surface p-0.5', className)}
      role="group"
      aria-label={t('topbar.language')}
    >
      {SUPPORTED_LANGUAGES.map((language) => (
        <button
          key={language}
          type="button"
          onClick={() => handleChange(language)}
          aria-pressed={current === language}
          className={cn(
            'h-[22px] min-w-[26px] rounded-[3px] px-1 text-[11px] font-semibold transition-colors duration-[120ms]',
            current === language
              ? 'bg-accent text-white'
              : 'text-content-muted hover:bg-surface-alt hover:text-content-primary',
          )}
        >
          {LABELS[language]}
        </button>
      ))}
    </div>
  );
}
