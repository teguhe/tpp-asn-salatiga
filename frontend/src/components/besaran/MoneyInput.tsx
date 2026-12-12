import { useEffect, useState } from 'react';

import { formatMoney, parseMoneyInput } from '@/lib/tppBesaran';
import { cn } from '@/lib/utils';

interface MoneyInputProps {
  value: number;
  onChange: (value: number) => void;
  disabled?: boolean;
  ariaLabel: string;
  className?: string;
}

/**
 * Input nominal Rupiah bergaya ledger: menampilkan pemisah ribuan saat
 * tidak fokus, dan angka murni saat diedit (tanpa `float` untuk simpan).
 */
export function MoneyInput({
  value,
  onChange,
  disabled = false,
  ariaLabel,
  className,
}: MoneyInputProps) {
  const [focused, setFocused] = useState(false);
  const [text, setText] = useState(() => (value ? String(value) : ''));

  useEffect(() => {
    if (!focused) {
      setText(value ? String(value) : '');
    }
  }, [value, focused]);

  return (
    <input
      type="text"
      inputMode="numeric"
      autoComplete="off"
      value={focused ? text : formatMoney(value)}
      onFocus={(event) => {
        setFocused(true);
        setText(value ? String(value) : '');
        event.currentTarget.select();
      }}
      onChange={(event) => {
        const digits = event.target.value.replace(/\D/g, '');
        setText(digits);
        onChange(parseMoneyInput(digits));
      }}
      onBlur={() => setFocused(false)}
      disabled={disabled}
      aria-label={ariaLabel}
      className={cn(
        'h-6 w-full rounded-sm border border-rule bg-surface px-1.5 text-right font-mono-num text-[11.5px] text-content-primary outline-none transition-colors duration-[120ms]',
        'focus:border-accent focus:ring-1 focus:ring-[color:var(--accent-primary)]/30',
        'disabled:cursor-not-allowed disabled:bg-surface-alt/60 disabled:text-content-muted',
        className,
      )}
    />
  );
}
