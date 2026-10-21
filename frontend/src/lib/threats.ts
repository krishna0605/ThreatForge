/** Known attacks from a public catalog, and what was found in the person's own files. */
import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { apiGet } from './api';
import type { Severity } from './scans';

export interface KnownAttack {
  id: string;
  title: string;
  product: string;
  description: string | null;
  action: string | null;
  added: string;
  ransomware: boolean;
  url: string;
}

export interface AttackPage {
  entries: KnownAttack[];
  total: number;
  catalog_total: number;
  published: string | null;
  source: { name: string; url: string };
}

export interface FileFinding {
  id: string;
  scan_id: string;
  severity: Severity;
  title: string;
  description: string | null;
  detected_at: string;
  filename: string | null;
}

export interface FoundAddress {
  address: string;
  files: { scan_id: string; filename: string }[];
  file_count: number;
}

export interface Places {
  countries: { code: string; addresses: FoundAddress[] }[];
  unknown: FoundAddress[];
  address_count: number;
  file_count: number;
}

export const ATTACKS_PER_PAGE = 15;

export const useAttacks = (q: string, ransomware: boolean, page: number, enabled: boolean) =>
  useQuery({
    queryKey: ['attacks', q, ransomware, page],
    queryFn: () =>
      apiGet<AttackPage>(`/threats/attacks?${new URLSearchParams({ q, ransomware: String(ransomware), page: String(page), per_page: String(ATTACKS_PER_PAGE) })}`),
    placeholderData: keepPreviousData,
    enabled,
  });

export const useFileFindings = (enabled: boolean) =>
  useQuery({
    queryKey: ['scans', 'findings'],
    queryFn: () => apiGet<{ findings: FileFinding[] }>('/threats/findings').then(({ findings }) => findings),
    enabled,
  });

export const usePlaces = () => useQuery({ queryKey: ['scans', 'places'], queryFn: () => apiGet<Places>('/threats/places') });

/** The outlines are only needed on the map, so they are a file of their own. */
export interface Outlines {
  width: number;
  height: number;
  shapes: [code: string, path: string][];
  dots: [code: string, x: number, y: number][];
}
export const useOutlines = () =>
  useQuery({
    queryKey: ['outlines'],
    queryFn: async (): Promise<Outlines> => {
      const response = await fetch('/art/countries.json');
      if (!response.ok) throw new Error('The map did not load');
      return response.json();
    },
    staleTime: Infinity,
  });

const names = new Intl.DisplayNames(['en'], { type: 'region' });
export function countryName(code: string) {
  try {
    return names.of(code) ?? code;
  } catch {
    return code;
  }
}
