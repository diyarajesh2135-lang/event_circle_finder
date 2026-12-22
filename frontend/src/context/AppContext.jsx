import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { api } from '../utils/api';

const AppContext = createContext(null);
const STORAGE_KEY = 'eventcircle.userId';

export function AppProvider({ children }) {
  const [user, setUser] = useState(null);
  const [booting, setBooting] = useState(() => Boolean(localStorage.getItem(STORAGE_KEY)));
  // Bumped after writes so views that show server data know to refetch.
  const [version, setVersion] = useState(0);

  useEffect(() => {
    const id = localStorage.getItem(STORAGE_KEY);
    if (!id) return;
    api(`/users/${id}`)
      .then(setUser)
      .catch((e) => {
        if (e.status === 404) localStorage.removeItem(STORAGE_KEY);
      })
      .finally(() => setBooting(false));
  }, []);

  const signIn = useCallback((u) => {
    localStorage.setItem(STORAGE_KEY, String(u.id));
    setUser(u);
  }, []);

  const signOut = useCallback(() => {
    localStorage.removeItem(STORAGE_KEY);
    setUser(null);
  }, []);

  const invalidate = useCallback(() => setVersion((v) => v + 1), []);

  const value = useMemo(
    () => ({ user, booting, signIn, signOut, version, invalidate }),
    [user, booting, signIn, signOut, version, invalidate],
  );
  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

// eslint-disable-next-line react-refresh/only-export-components
export function useApp() {
  return useContext(AppContext);
}
