import { useCallback, useEffect, useRef, useState } from 'react';

/**
 * Runs `fn(signal)` on mount and whenever `deps` change; exposes reload().
 * `data` keeps the previous result while a new request is in flight.
 */
export function useAsync(fn, deps = []) {
  const [tick, setTick] = useState(0);
  const key = `${tick}|${JSON.stringify(deps)}`;
  const [result, setResult] = useState({ key: null, data: null, error: null });
  const fnRef = useRef(fn);

  useEffect(() => {
    fnRef.current = fn;
  });

  useEffect(() => {
    const controller = new AbortController();
    fnRef.current(controller.signal).then(
      (data) => setResult({ key, data, error: null }),
      (error) => {
        if (error.name !== 'AbortError') setResult((r) => ({ key, data: r.data, error }));
      },
    );
    return () => controller.abort();
  }, [key]);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  const settled = result.key === key;
  return {
    data: result.error && settled ? null : result.data,
    error: settled ? result.error : null,
    loading: !settled,
    reload,
  };
}
