import { useState } from 'react';
import { api } from '../../../../packages/shared/src/api';
import type { BirthProfileInput, Tradition } from '../../../../packages/shared/src/types';
import { ArtSlot } from '../components/ArtSlot';
import { EMPTY_BIRTH, PlaceSearch, TimeFields } from '../components/BirthForm';
import { BrowserChart } from './BrowserChart';
import { Orrery } from '../components/Orrery';
import { ErrorNote, Field, Rule } from '../components/ui';
import { LANGUAGES, useI18n } from '../i18n';
import { go, useApp } from '../state';

export function Welcome() {
  const { t } = useI18n();
  return (
    <main className="welcome" id="main">
      <div className="welcome-art">
        <ArtSlot slot="hero-atlas" decorative />
        <Orrery />
      </div>
      <div className="welcome-copy">
        <p className="eyebrow">{t('app.name')}</p>
        <h1 className="display">{t('welcome.title')}</h1>
        <Rule />
        <p className="lede">{t('welcome.body')}</p>
        <div className="actions">
          <a className="btn btn-primary" href="#/onboarding">{t('welcome.begin')}</a>
          <a className="btn btn-quiet" href="#/auth">{t('welcome.signin')}</a>
        </div>
        <p className="hint">{t(STATIC_PAGES ? 'onb.pages_note' : 'welcome.note')}</p>
      </div>
    </main>
  );
}

const INTERESTS = ['career', 'relationships', 'growth', 'timing', 'learning', 'family'];

export function Onboarding() {
  const { t, lang, setLang } = useI18n();
  const app = useApp();
  const [step, setStep] = useState(0);
  const [v, setV] = useState<BirthProfileInput>({ ...EMPTY_BIRTH, name: app.user?.display_name ?? '' });
  const [tradition, setTradition] = useState<Tradition>('western');
  const [interests, setInterests] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const set = (p: Partial<BirthProfileInput>) => setV((o) => ({ ...o, ...p }));
  const total = 4;
  const today = new Date().toISOString().slice(0, 10);

  const canNext = [
    v.name.trim().length > 0,
    /^\d{4}-\d{2}-\d{2}$/.test(v.birth_date) && (v.time_accuracy === 'unknown' || !!v.birth_time),
    !Number.isNaN(v.latitude) && !Number.isNaN(v.longitude) && !!v.timezone,
    true,
  ][step];

  const finish = async () => {
    setBusy(true); setError('');
    try {
      if (!app.user) await api.guest();
      await api.updatePreferences({ tradition, language: lang, interests });
      await api.createProfile({ ...v, relation: 'self', is_primary: true });
      await app.refresh();
      go('/home');
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  if (STATIC_PAGES && step === total) return <BrowserChart birth={v} tradition={tradition} setTradition={setTradition} back={() => setStep(total - 1)} />;

  return (
    <main className="onboarding" id="main">
      <div className="onb-art"><ArtSlot slot="onboarding-sky" decorative /></div>
      <form className="onb-card" onSubmit={(e: { preventDefault(): void }) => { e.preventDefault(); if (!canNext) return; if (step < total - 1) setStep(step + 1); else if (STATIC_PAGES) setStep(total); else finish(); }}>
        <p className="eyebrow">{t('onb.step', { n: step + 1, total })}</p>
        <div className="progress" aria-hidden="true"><span style={{ width: `${((step + 1) / total) * 100}%` }} /></div>

        {step === 0 && (
          <>
            <h1 className="title">{t('onb.name.title')}</h1>
            <Field id="oname" label={t('onb.name.label')}>
              <input id="oname" autoFocus required maxLength={80} value={v.name} onChange={(e: { target: HTMLInputElement }) => set({ name: e.target.value })} />
            </Field>
          </>
        )}
        {step === 1 && (
          <>
            <h1 className="title">{t('onb.date.title')}</h1>
            <Field id="odate" label={t('onb.date.label')}>
              <input id="odate" type="date" required min="1800-01-01" max={today} value={v.birth_date}
                onChange={(e: { target: HTMLInputElement }) => set({ birth_date: e.target.value })} />
            </Field>
            <TimeFields value={v} set={set} />
          </>
        )}
        {step === 2 && (
          <>
            <h1 className="title">{t('onb.place.title')}</h1>
            <PlaceSearch value={v} onPick={set} />
          </>
        )}
        {step === 3 && (
          <>
            <h1 className="title">{t('onb.prefs.title')}</h1>
            <fieldset className="field">
              <legend>{t('onb.prefs.tradition')}</legend>
              <div className="choice-cards">
                {(['western', 'vedic'] as Tradition[]).map((tr) => (
                  <label key={tr} className={`choice ${tradition === tr ? 'on' : ''}`}>
                    <input type="radio" name="tradition" checked={tradition === tr} onChange={() => setTradition(tr)} />
                    <strong>{t(`common.${tr}`)}</strong>
                    <span>{t(`onb.prefs.${tr}_desc`)}</span>
                  </label>
                ))}
              </div>
              <p className="hint">{t('onb.prefs.tradition_note')}</p>
            </fieldset>
            <Field id="olang" label={t('onb.prefs.language')}>
              <select id="olang" value={lang} onChange={(e: { target: HTMLSelectElement }) => setLang(e.target.value)}>
                {LANGUAGES.map((l) => <option key={l.code} value={l.code}>{l.label}</option>)}
              </select>
            </Field>
            <fieldset className="field">
              <legend>{t('onb.prefs.interests')} <span className="hint">({t('common.optional')})</span></legend>
              <div className="chips">
                {INTERESTS.map((i) => (
                  <button type="button" key={i} aria-pressed={interests.includes(i)} className={`chip ${interests.includes(i) ? 'on' : ''}`}
                    onClick={() => setInterests((xs) => xs.includes(i) ? xs.filter((x) => x !== i) : [...xs, i])}>
                    {t(`interest.${i}`)}
                  </button>
                ))}
              </div>
            </fieldset>
          </>
        )}

        {error && <ErrorNote message={error} />}
        <div className="actions">
          {step > 0 && <button type="button" className="btn btn-quiet" onClick={() => setStep(step - 1)}>{t('common.back')}</button>}
          <button className="btn btn-primary" disabled={!canNext || busy}>{step < total - 1 ? t('common.next') : t('onb.finish')}</button>
        </div>
      </form>
    </main>
  );
}
