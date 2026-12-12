import { useMemo } from 'react';

import { useQuery } from '@tanstack/react-query';

import { api } from '@/lib/api';
import type { MasterUnit, MasterUnitListResponse } from '@/types/tpp-besaran';

export interface IndukOption {
  indukId: string;
  namaUnit: string;
}

/**
 * Hook daftar unit kerja (hierarki induk OPD → unit posisi) untuk form besaran.
 * Diambil sekali per sesi (`staleTime` 5 menit) dan difilter di sisi klien.
 */
export function useMasterUnits(enabled: boolean) {
  const query = useQuery({
    queryKey: ['master-units'],
    queryFn: () => api.get<MasterUnitListResponse>('/masters/units?limit=2000'),
    enabled,
    staleTime: 5 * 60 * 1000,
  });

  const units = useMemo<MasterUnit[]>(() => query.data?.items ?? [], [query.data]);

  const indukOptions = useMemo<IndukOption[]>(() => {
    const map = new Map<string, string>();

    for (const unit of units) {
      const indukId = (unit.induk_id || unit.unit_id).toUpperCase();
      const isRoot = unit.unit_id.toUpperCase() === indukId;
      const current = map.get(indukId) ?? '';

      if (!current || isRoot) {
        map.set(indukId, unit.nama_unit || current);
      }
    }

    return [...map.entries()]
      .map(([indukId, namaUnit]) => ({ indukId, namaUnit }))
      .sort((a, b) => a.indukId.localeCompare(b.indukId, 'id'));
  }, [units]);

  const unitsFor = (indukId: string): MasterUnit[] => {
    const target = indukId.toUpperCase();

    return units
      .filter((unit) => (unit.induk_id || unit.unit_id).toUpperCase() === target)
      .sort((a, b) => a.unit_id.localeCompare(b.unit_id, 'id'));
  };

  return {
    units,
    indukOptions,
    unitsFor,
    isLoading: query.isLoading,
    isError: query.isError,
  };
}
