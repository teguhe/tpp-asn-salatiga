import { useEffect, useState } from 'react';

/**
 * Mendeteksi mode cetak (`@media print`) agar grid dapat merender
 * SELURUH baris terfilter saat dicetak, meskipun di layar terpaginasi.
 * (prd.md §4.7 & design.md §6.3)
 */
export function usePrintMode(): boolean {
  const [isPrinting, setIsPrinting] = useState(false);

  useEffect(() => {
    if (typeof window === 'undefined') {
      return;
    }

    const mediaQuery = window.matchMedia('print');

    const handleMediaChange = (event: MediaQueryListEvent) => setIsPrinting(event.matches);
    const handleBeforePrint = () => setIsPrinting(true);
    const handleAfterPrint = () => setIsPrinting(false);

    setIsPrinting(mediaQuery.matches);

    mediaQuery.addEventListener('change', handleMediaChange);
    window.addEventListener('beforeprint', handleBeforePrint);
    window.addEventListener('afterprint', handleAfterPrint);

    return () => {
      mediaQuery.removeEventListener('change', handleMediaChange);
      window.removeEventListener('beforeprint', handleBeforePrint);
      window.removeEventListener('afterprint', handleAfterPrint);
    };
  }, []);

  return isPrinting;
}
