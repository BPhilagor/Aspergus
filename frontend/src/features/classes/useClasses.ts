import { useCallback, useEffect, useState } from 'react';
import * as classesApi from '../../api/classes';
import type { Classroom } from '../../api/types';

/** State and actions returned by `useClasses`. */
export interface ClassesState {
  classes: Classroom[];
  loading: boolean;
  error: unknown;
  create: (name: string) => Promise<void>;
  join: (code: string) => Promise<void>;
}

/**
 * Loads the current user's classes and exposes create/join actions that
 * refresh the list.
 *
 * @returns The classes, loading and error state, and actions.
 */
export function useClasses(): ClassesState {
  const [classes, setClasses] = useState<Classroom[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<unknown>(null);

  const refresh = useCallback(async () => {
    try {
      setClasses(await classesApi.fetchClasses());
      setError(null);
    } catch (caught) {
      setError(caught);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    classesApi
      .fetchClasses()
      .then((loaded) => active && setClasses(loaded))
      .catch((caught: unknown) => active && setError(caught))
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, []);

  const create = useCallback(
    async (name: string) => {
      await classesApi.createClass(name);
      await refresh();
    },
    [refresh],
  );

  const join = useCallback(
    async (code: string) => {
      await classesApi.joinClass(code);
      await refresh();
    },
    [refresh],
  );

  return { classes, loading, error, create, join };
}
