/** Sizes and dates, written the same way on every page. */
export function fileSize(bytes?: number | null) {
  if (bytes === null || bytes === undefined) return 'Unknown size';
  if (bytes < 1024) return `${bytes} B`;
  const steps = ['KB', 'MB', 'GB'];
  let value = bytes / 1024;
  let step = 0;
  while (value >= 1024 && step < steps.length - 1) {
    value /= 1024;
    step += 1;
  }
  return `${value.toFixed(value < 10 ? 1 : 0)} ${steps[step]}`;
}

export function duration(seconds?: number | null) {
  if (seconds === null || seconds === undefined) return '';
  // Most scans end within a second.
  if (seconds < 10 && !Number.isInteger(seconds)) return `${Math.max(seconds, 0.01).toFixed(2)} s`;
  return seconds < 60 ? `${Math.round(seconds)} s` : `${Math.floor(seconds / 60)} min ${Math.round(seconds % 60)} s`;
}

/** How long one check took. Most need a few thousandths of a second. */
export const shortTime = (ms: number) => (ms < 1000 ? `${Math.max(Math.round(ms), 1)} ms` : duration(ms / 1000));

export const fullDate = (when: string | Date) =>
  new Date(when).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });

export const dayDate = (when: string | Date) => new Date(when).toLocaleDateString(undefined, { dateStyle: 'medium' });

/** The time for today, "Yesterday", or a short date. */
export function shortDate(when: string | Date, now = new Date()) {
  const date = new Date(when);
  const midnight = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  if (date >= midnight) return date.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' });
  if (midnight.getTime() - date.getTime() <= 86_400_000) return 'Yesterday';
  return date.toLocaleDateString(undefined, {
    day: 'numeric',
    month: 'short',
    ...(date.getFullYear() !== now.getFullYear() && { year: 'numeric' }),
  });
}

export const plural = (count: number, one: string, many = `${one}s`) =>
  `${count.toLocaleString()} ${count === 1 ? one : many}`;
