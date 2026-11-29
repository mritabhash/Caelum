import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import { api } from '../../../packages/shared/src/api';
import type { BirthProfile, Tradition, User } from '../../../packages/shared/src/types';

interface AppState {
  user: User | null;
  profiles: BirthProfile[];
  ready: boolean;
  tradition: Tradition;
  setUser: (u: User | null) => void;
  refresh: () => Promise<void>;
  setTradition: (t: Tradition) => void;
  primary: BirthProfile | undefined;
}

const Ctx = createContext<AppState | null>(null);

export function AppProvider({ children }: { children?: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [profiles, setProfiles] = useState<BirthProfile[]>([]);
  const [ready, setReady] = useState(false);
  const [tradition, setTraditionState] = useState<Tradition>('western');

  const refresh = async () => {
    const { user: u } = await api.me();
    setUser(u);
    if (u) {
      setTraditionState(u.preferences.tradition);
      setProfiles((await api.profiles()).profiles);
    } else {
      setProfiles([]);
    }
  };

  useEffect(() => { if (STATIC_PAGES) { setReady(true); return; } refresh().finally(() => setReady(true)); }, []);

  const setTradition = (t: Tradition) => {
    setTraditionState(t);
    if (user) api.updatePreferences({ tradition: t }).catch(() => undefined);
  };

  const primary = profiles.find((p) => p.is_primary) ?? profiles[0];
  return (
    <Ctx.Provider value={{ user, profiles, ready, tradition, setUser, refresh, setTradition, primary }}>
      {children}
    </Ctx.Provider>
  );
}

export function useApp(): AppState {
  const c = useContext(Ctx);
  if (!c) throw new Error('AppProvider missing');
  return c;
}

// --- hash router
export function useRoute(): { path: string; parts: string[] } {
  const read = () => (window.location.hash.replace(/^#/, '') || '/');
  const [path, setPath] = useState(read());
  useEffect(() => {
    const on = () => { setPath(read()); window.scrollTo(0, 0); };
    window.addEventListener('hashchange', on);
    return () => window.removeEventListener('hashchange', on);
  }, []);
  return { path, parts: path.split('/').filter(Boolean) };
}

export const go = (path: string) => { window.location.hash = path; };
