import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { api, tokenStore } from '../utils/api';

const AppContext = createContext(null);

export function AppProvider({ children }) {
  const [user, setUser] = useState(null);
  const [booting, setBooting] = useState(() => Boolean(tokenStore.get()));
  // Bumped after writes so views that show server data know to refetch.
  const [version, setVersion] = useState(0);

  useEffect(() => {
    if (!tokenStore.get()) return;
    api('/auth/me')
      .then(setUser)
      .catch((e) => {
        if (e.status === 401) tokenStore.clear();
      })
      .finally(() => setBooting(false));
  }, []);

  const signIn = useCallback(({ token, user: u }) => {
    tokenStore.set(token);
    setUser(u);
    setVersion((v) => v + 1);
  }, []);

  const signOut = useCallback(async () => {
    try {
      await api('/auth/logout', { method: 'POST' });
    } catch {
      /* token may already be invalid; clear locally regardless */
    }
    tokenStore.clear();
    setUser(null);
    setVersion((v) => v + 1);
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
