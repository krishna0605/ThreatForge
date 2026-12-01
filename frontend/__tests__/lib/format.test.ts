import { kindOf, refusal } from '@/lib/fileKind';
import { duration, fileSize, plural, shortDate } from '@/lib/format';

const fileOf = (name: string, size = 10, start: number[] = []) => {
  const file = new File(['x'.repeat(10)], name);
  Object.defineProperty(file, 'size', { value: size });
  Object.defineProperty(file, 'slice', { value: () => ({ arrayBuffer: async () => new Uint8Array(start).buffer }) });
  return file;
};

it('writes sizes in the largest fitting unit', () => {
  expect([null, 0, 1023, 1536, 665536, 50 * 1024 * 1024].map(fileSize)).toEqual([
    'Unknown size', '0 B', '1023 B', '1.5 KB', '650 KB', '50 MB',
  ]);
});

it('writes durations and amounts', () => {
  expect([null, 0.004, 0.4, 3, 12.4, 75].map(duration)).toEqual(['', '0.01 s', '0.40 s', '3 s', '12 s', '1 min 15 s']);
  expect([plural(1, 'scan'), plural(0, 'scan'), plural(2, 'entry', 'entries')]).toEqual(['1 scan', '0 scans', '2 entries']);
});

it('shortens dates by how long ago they are', () => {
  const now = new Date(2026, 11, 24, 12);
  expect(shortDate(new Date(2026, 11, 24, 9, 5), now)).toMatch(/9:05/);
  expect(shortDate(new Date(2026, 11, 23, 9), now)).toBe('Yesterday');
  expect(shortDate(new Date(2026, 11, 22, 9), now)).not.toMatch(/2026/);
  expect(shortDate(new Date(2025, 11, 22, 9), now)).toMatch(/2025/);
});

it('trusts the first bytes of a file more than its name', async () => {
  expect(await kindOf(fileOf('holiday.jpg', 10, [0x4d, 0x5a, 0x90, 0]))).toBe('program');
  expect(await kindOf(fileOf('notes.txt'))).toBe('text');
  expect(await kindOf(fileOf('unknown'))).toBe('other');
});

it('explains why a file cannot be scanned', () => {
  expect(refusal(fileOf('SETUP.EXE'))).toBe('');
  expect(refusal(fileOf('photo.heic'))).toMatch(/cannot be scanned/);
  expect(refusal(fileOf('notes.txt', 0))).toMatch(/empty/);
  expect(refusal(fileOf('big.zip', 50 * 1024 * 1024 + 1))).toMatch(/50 MB/);
});
