import { useEffect, useState } from 'react';

/** Refresh period of the elapsed time, in milliseconds. */
export const ELAPSED_TICK_MS = 1000;

/**
 * Counts the seconds since the component was mounted, for "still working" indicators.
 *
 * @returns Whole seconds elapsed.
 */
export function useElapsedSeconds(): number {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const start = Date.now();
    const timer = window.setInterval(() => {
      setSeconds(Math.floor((Date.now() - start) / ELAPSED_TICK_MS));
    }, ELAPSED_TICK_MS);
    return () => window.clearInterval(timer);
  }, []);
  return seconds;
}
