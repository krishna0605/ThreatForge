import { CHAPTERS, PAGE_INDEX, PARTS } from '@/components/site/docs/map/parts';
import { searchDocs } from '@/components/site/docs/search';

it('finds words inside tables, not only titles', () => {
  expect(searchDocs(PAGE_INDEX, 'entropy')[0].href).toBe('#checks');
});

it('leads to the part about signatures', () => {
  expect(searchDocs(PAGE_INDEX, 'signatures and public lists')[0].href).toBe('#signatures');
});

it('puts title matches first', () => {
  expect(searchDocs(PAGE_INDEX, 'status codes')[0].href).toBe('#status-codes');
});

it('returns nothing for an empty or unknown search', () => {
  expect(searchDocs(PAGE_INDEX, '  ')).toEqual([]);
  expect(searchDocs(PAGE_INDEX, 'zzzz')).toEqual([]);
});

it('gives every section its own address', () => {
  const addresses = PAGE_INDEX.map(({ href }) => href);
  expect(new Set(addresses).size).toBe(addresses.length);
});

it('tells the purpose, the technology and the protection of all six parts', () => {
  expect(CHAPTERS.map(({ id }) => id)).toEqual(['start', ...PARTS.map(({ id }) => id), 'roadmap']);
  expect(PARTS).toHaveLength(6);
  for (const { purpose, stack, security, short } of PARTS) {
    expect([purpose.length, stack.length, security.length].every(Boolean)).toBe(true);
    expect(Object.values(short).every((text) => text.length <= 24)).toBe(true);
  }
});
