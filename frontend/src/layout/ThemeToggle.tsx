import { Moon, Sun } from 'lucide-react';
import { useTranslation } from 'react-i18next';

import { useTheme } from '@/context/ThemeContext';
import { cn } from '@/lib/utils';

interface ThemeToggleProps {
  className?: string;
}

/**
 * Toggle Dark/Light Mode (design.md §5.4).
 * Ikon `Sun` saat Dark Mode aktif, `Moon` saat Light Mode aktif.
 * Tema dibaca dari `localStorage` oleh script anti-FOUC di index.html.
 */
export function ThemeToggle({ className }: ThemeToggleProps) {
  const { t } = useTranslation();
  const { theme, toggleTheme } = useTheme();
  const isDark = theme === 'dark';

  return (
    <button
      type="button"
      onClick={toggleTheme}
      className={cn('btn-icon', className)}
      aria-label={isDark ? t('topbar.themeLight') : t('topbar.themeDark')}
      title={isDark ? t('topbar.themeLight') : t('topbar.themeDark')}
      aria-pressed={isDark}
    >
      {isDark ? (
        <Sun className="h-4 w-4" aria-hidden="true" />
      ) : (
        <Moon className="h-4 w-4" aria-hidden="true" />
      )}
    </button>
  );
}
