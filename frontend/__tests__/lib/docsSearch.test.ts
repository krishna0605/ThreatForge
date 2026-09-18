import { searchDocs } from '@/components/site/docs/DocsBar';
import { SEARCH_INDEX, TOPICS } from '@/components/site/docs/topics';

jest.mock('next/navigation', () => ({ usePathname: () => '/documentation', useRouter: () => ({ push: jest.fn() }) }));

it('finds words inside tables, not only titles', () => {
  const [first] = searchDocs(SEARCH_INDEX, 'entropy');
  expect(first.href).toBe('/documentation/detection#checks');
});

it('puts title matches first', () => {
  expect(searchDocs(SEARCH_INDEX, 'status codes')[0].href).toBe('/documentation/api#status-codes');
});

it('returns nothing for an empty or unknown search', () => {
  expect(searchDocs(SEARCH_INDEX, '  ')).toEqual([]);
  expect(searchDocs(SEARCH_INDEX, 'zzzz')).toEqual([]);
});

it('gives every section its own address', () => {
  const addresses = SEARCH_INDEX.map(({ href }) => href);
  expect(new Set(addresses).size).toBe(addresses.length);
  expect(TOPICS).toHaveLength(8);
});
