import { useEffect, useState } from 'react';
import { api } from '../../../../packages/shared/src/api';
import { ErrorNote, Field } from '../components/ui';
import { useI18n } from '../i18n';
import { go, useApp } from '../state';

export function Auth({ mode: initialMode }: { mode?: 'signin' | 'signup' }) {
  const { t } = useI18n();
  const app = useApp();
  const [mode, setMode] = useState<'signin' | 'signup'>(initialMode ?? (app.user?.is_guest ? 'signup' : 'signin'));
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [name, setName] = useState(app.user?.display_name ?? app.primary?.name ?? '');
  const [age, setAge] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [providers, setProviders] = useState<Record<string, boolean>>({});

  useEffect(() => { api.providers().then(setProviders).catch(() => undefined); }, []);

  const submit = async () => {
    setBusy(true); setError('');
    try {
      if (mode === 'signup') await api.register({ email, password, display_name: name, age_confirmed: age });
      else await api.login({ email, password });
      await app.refresh();
      go('/home');
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };

  return (
    <main className="auth" id="main">
      <form className="onb-card" onSubmit={(e: { preventDefault(): void }) => { e.preventDefault(); submit(); }}>
        <h1 className="title">{mode === 'signup' ? t('auth.signup') : t('auth.signin')}</h1>
        {app.user?.is_guest && mode === 'signup' && <p className="lede small">{t('auth.guest_upgrade')}</p>}
        {(providers.google || providers.apple) && (
          <div className="stack-sm">
            {providers.google && <a className="btn btn-quiet wide" href="/api/auth/oauth/google/start">{t('auth.google')}</a>}
            {providers.apple && <a className="btn btn-quiet wide" href="/api/auth/oauth/apple/start">{t('auth.apple')}</a>}
            <div className="or"><span>or</span></div>
          </div>
        )}
        {mode === 'signup' && (
          <Field id="aname" label={t('auth.name')}>
            <input id="aname" required maxLength={80} value={name} onChange={(e: { target: HTMLInputElement }) => setName(e.target.value)} />
          </Field>
        )}
        <Field id="aemail" label={t('auth.email')}>
          <input id="aemail" type="email" required autoComplete="email" value={email} onChange={(e: { target: HTMLInputElement }) => setEmail(e.target.value)} />
        </Field>
        <Field id="apass" label={t('auth.password')} hint={mode === 'signup' ? t('auth.password_hint') : undefined}>
          <input id="apass" type="password" required minLength={mode === 'signup' ? 10 : 1} autoComplete={mode === 'signup' ? 'new-password' : 'current-password'}
            value={password} onChange={(e: { target: HTMLInputElement }) => setPassword(e.target.value)} aria-describedby="apass-hint" />
        </Field>
        {mode === 'signup' && (
          <label className="check">
            <input type="checkbox" checked={age} onChange={(e: { target: HTMLInputElement }) => setAge(e.target.checked)} required />
            {t('auth.age', { age: 16 })}
          </label>
        )}
        {error && <ErrorNote message={error} />}
        <button className="btn btn-primary wide" disabled={busy}>{mode === 'signup' ? t('auth.signup') : t('auth.signin')}</button>
        <button type="button" className="btn btn-link" onClick={() => setMode(mode === 'signup' ? 'signin' : 'signup')}>
          {mode === 'signup' ? t('auth.switch_to_signin') : t('auth.switch_to_signup')}
        </button>
      </form>
    </main>
  );
}
