import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';

import en from './locales/en.json';
import id from './locales/id.json';

export const SUPPORTED_LANGUAGES = ['id', 'en'] as const;
export type AppLanguage = (typeof SUPPORTED_LANGUAGES)[number];

const STORAGE_KEY = 'app_language';

function isAppLanguage(value: string | null | undefined): value is AppLanguage {
  return value === 'id' || value === 'en';
}

function getInitialLanguage(): AppLanguage {
  if (typeof window === 'undefined') {
    return 'id';
  }

  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);

    if (isAppLanguage(stored)) {
      return stored;
    }
  } catch {
    /* localStorage tidak tersedia (mode privat) — pakai default. */
  }

  const envDefault = import.meta.env.VITE_DEFAULT_LOCALE;

  if (isAppLanguage(envDefault)) {
    return envDefault;
  }

  return 'id';
}

const initialLanguage = getInitialLanguage();

void i18n.use(initReactI18next).init({
  resources: {
    id: { translation: id },
    en: { translation: en },
  },
  lng: initialLanguage,
  fallbackLng: 'id',
  supportedLngs: SUPPORTED_LANGUAGES,
  interpolation: {
    escapeValue: false,
  },
  returnNull: false,
});

if (typeof document !== 'undefined') {
  document.documentElement.lang = initialLanguage;
}

/**
 * Simpan preferensi bahasa ke localStorage & sinkronkan atribut `lang`.
 */
export function persistLanguage(language: AppLanguage): void {
  if (typeof window !== 'undefined') {
    try {
      window.localStorage.setItem(STORAGE_KEY, language);
    } catch {
      /* localStorage tidak tersedia — preferensi tidak dipersistenkan. */
    }
  }

  if (typeof document !== 'undefined') {
    document.documentElement.lang = language;
  }
}

export default i18n;
