import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import en from '../../../packages/i18n/locales/en.json';

type Dict = Record<string, string | Record<string, string>>;

// Languages with a translation file. Others in the roadmap (es, fr, de, pt, zh,
// ja, ko, ar, id) are added by dropping a JSON file in packages/i18n/locales.
export const LANGUAGES: { code: string; label: string; dir: 'ltr' | 'rtl' }[] = [
  { code: 'en', label: 'English', dir: 'ltr' },
  { code: 'hi', label: 'हिन्दी', dir: 'ltr' },
  { code: 'bn', label: 'বাংলা', dir: 'ltr' },
];
const RTL = new Set(['ar', 'he', 'fa', 'ur']);

interface I18n {
  lang: string;
  t: (key: string, vars?: Record<string, string | number>) => string;
  setLang: (l: string) => void;
  fmtDate: (iso: string, opts?: Intl.DateTimeFormatOptions) => string;
  fmtNum: (n: number, digits?: number) => string;
}

const base = en as unknown as Dict;
const Ctx = createContext<I18n>({
  lang: 'en', t: (k) => k, setLang: () => undefined,
  fmtDate: (s) => s, fmtNum: (n) => String(n),
});

function interpolate(s: string, vars?: Record<string, string | number>): string {
  return vars ? s.replace(/\{(\w+)\}/g, (_, k: string) => (k in vars ? String(vars[k]) : `{${k}}`)) : s;
}

export function I18nProvider({ initial, children }: { initial: string; children?: ReactNode }) {
  const [lang, setLang] = useState(initial);
  const [dict, setDict] = useState<Dict>(base);

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = RTL.has(lang.split('-')[0]) ? 'rtl' : 'ltr';
    if (lang === 'en') { setDict(base); return; }
    let live = true;
    fetch(`/locales/${lang}.json`).then((r) => (r.ok ? r.json() : {})).then((d: Dict) => {
      if (live) setDict({ ...base, ...d });
    }).catch(() => setDict(base));
    return () => { live = false; };
  }, [lang]);

  const t = (key: string, vars?: Record<string, string | number>) => {
    const v = dict[key];
    return interpolate(typeof v === 'string' ? v : key, vars);
  };
  const fmtDate = (iso: string, opts: Intl.DateTimeFormatOptions = { dateStyle: 'medium' }) => {
    try { return new Intl.DateTimeFormat(lang, opts).format(new Date(iso)); } catch { return iso; }
  };
  const fmtNum = (n: number, digits = 0) => new Intl.NumberFormat(lang, { maximumFractionDigits: digits }).format(n);
  return <Ctx.Provider value={{ lang, t, setLang, fmtDate, fmtNum }}>{children}</Ctx.Provider>;
}

export const useI18n = () => useContext(Ctx);
