import { apiGet } from './api';
import { takeEarlyData } from './early';

/** A request for `useQuery`. An answer that came early is on the page at once, without a placeholder. */
export const ask = <T, R = T>(path: string, pick: (answer: T) => R = (answer) => answer as unknown as R) => ({
  queryFn: () => apiGet<T>(path).then(pick),
  initialData: () => {
    const early = takeEarlyData(path) as T | undefined;
    return early && pick(early);
  },
});
