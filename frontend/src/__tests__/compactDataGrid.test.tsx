import { useMemo, useState } from 'react';

import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import '@/i18n';
import { CompactDataGrid } from '@/components/ledger/CompactDataGrid';

interface Row {
  id: number;
}

/**
 * Regresi: sel grid yang berisi input tidak boleh di-unmount lalu mount ulang
 * saat definisi kolom dibangun ulang (mis. setiap ketikan mengubah `drafts`).
 *
 * Bug lama: `@tanstack/react-table` v8.20 memakai `React.createElement(fn)`
 * untuk renderer sel sehingga identitas fungsi yang berubah tiap render
 * memaksa React mengganti DOM input → fokus hilang, hanya 1 digit tersimpan.
 */
function Harness() {
  const [tick, setTick] = useState(0);

  const columns = useMemo(
    () => [
      {
        id: 'nilai',
        header: () => 'Nilai',
        cell: () => <input data-testid="cell-input" aria-label="nilai" />,
      },
    ],
    [tick],
  );

  return (
    <div>
      <button type="button" onClick={() => setTick((value) => value + 1)}>
        rerender
      </button>
      <CompactDataGrid<Row>
        data={[{ id: 1 }]}
        columns={columns}
        getRowId={(row) => String(row.id)}
      />
    </div>
  );
}

describe('CompactDataGrid — stabilitas input di dalam sel', () => {
  it('mempertahankan node, fokus, dan isi input saat kolom dibangun ulang', () => {
    render(<Harness />);

    const input = screen.getByTestId('cell-input') as HTMLInputElement;
    input.focus();
    fireEvent.change(input, { target: { value: '12345678' } });

    expect(input.value).toBe('12345678');
    expect(document.activeElement).toBe(input);

    fireEvent.click(screen.getByRole('button', { name: 'rerender' }));

    const after = screen.getByTestId('cell-input') as HTMLInputElement;

    expect(after).toBe(input);
    expect(document.activeElement).toBe(input);
    expect(after.value).toBe('12345678');
  });
});
