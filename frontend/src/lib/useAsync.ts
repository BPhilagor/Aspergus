import { useCallback, useEffect, useState } from 'react';

/** State returned by `useAsync`. */
export interface AsyncState<T> {
  data: T | null;
  error: unknown;
  loading: boolean;
  /** Runs the loader again and replaces `data`. */
  reload: () => Promise<void>;
}

/**
 * Runs an async loader on mount and whenever it changes, ignoring results
 * that arrive after unmount.
 *
 * @param loader - Memoized function returning the data (wrap it in `useCallback`).
 * @returns The data, error and loading state, and a `reload` action.
 */
export function useAsync<T>(loader: () => Promise<T>): AsyncState<T> {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    loader()
      .then((value) => active && (setData(value), setError(null)))
      .catch((caught: unknown) => active && setError(caught))
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, [loader]);

  const reload = useCallback(async () => {
    try {
      setData(await loader());
      setError(null);
    } catch (caught) {
      setError(caught);
    }
  }, [loader]);

  return { data, error, loading, reload };
}
