import { useState } from 'react';
import { api } from '../../../../packages/shared/src/api';
import type { Aspect, Koota, Tradition } from '../../../../packages/shared/src/types';
import { SIGN_GLYPH } from '../astro';
import { ArtSlot } from '../components/ArtSlot';
import { Card, ErrorNote, Segmented, Spinner } from '../components/ui';
import { useI18n } from '../i18n';
import { useApp } from '../state';

export function Compatibility() {
  const { t } = useI18n();
  const app = useApp();
  const [a, setA] = useState(app.primary?.id ?? '');
  const [b, setB] = useState(app.profiles.find((p) => p.id !== app.primary?.id)?.id ?? '');
  const [system, setSystem] = useState<Tradition>(app.tradition);
  const [result, setResult] = useState<Record<string, any> | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  if (app.profiles.length < 2) {
    return (
      <main className="page" id="main">
        <Card title={t('compat.title')}>
          <ArtSlot slot="compat-emblem" decorative className="thumb-lg" />
          <p>{t('compat.need_two')}</p>
          <a className="btn btn-primary" href="#/profiles">{t('profiles.add')}</a>
        </Card>
      </main>
    );
  }

  const compare = async () => {
    setBusy(true); setError(''); setResult(null);
    try { setResult(await api.compatibility({ profile_a: a, profile_b: b, system })); }
    catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };

  return (
    <main className="page compat" id="main">
      <header className="page-head"><h1 className="display-sm">{t('compat.title')}</h1></header>
      <Card>
        <form className="compat-form" onSubmit={(e: { preventDefault(): void }) => { e.preventDefault(); compare(); }}>
          <label className="inline-select">{t('compat.person_a')}
            <select value={a} onChange={(e: { target: HTMLSelectElement }) => setA(e.target.value)}>
              {app.profiles.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          </label>
          <label className="inline-select">{t('compat.person_b')}
            <select value={b} onChange={(e: { target: HTMLSelectElement }) => setB(e.target.value)}>
              {app.profiles.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          </label>
          <Segmented label={t('chat.tradition')} value={system} onChange={setSystem}
            options={[{ value: 'vedic', label: t('common.vedic') }, { value: 'western', label: t('common.western') }]} />
          <button className="btn btn-primary" disabled={busy || !a || !b || a === b}>{t('compat.compare')}</button>
        </form>
      </Card>
      {error && <ErrorNote message={error} />}
      {busy && <Spinner />}
      {result?.system === 'vedic' && <VedicResult r={result} />}
      {result?.system === 'western' && <WesternResult r={result} />}
    </main>
  );
}

function VedicResult({ r }: { r: Record<string, any> }) {
  const { t } = useI18n();
  const ak = r.ashtakoota;
  return (
    <div className="compat-grid">
      <Card title={`${r.people.person_a} · ${r.people.person_b}`}>
        <div className="score">
          <svg viewBox="0 0 120 120" className="score-ring" aria-hidden="true">
            <circle cx="60" cy="60" r="50" className="ring-faint" />
            <circle cx="60" cy="60" r="50" className="score-arc" strokeDasharray={`${(ak.total / ak.max) * 314} 314`} transform="rotate(-90 60 60)" />
          </svg>
          <p className="score-text"><strong>{ak.total}</strong><small>/ {ak.max}</small></p>
        </div>
        <p className="lede small">{t('compat.score', { score: ak.total, max: ak.max })}</p>
        <p className="hint">{ak.note}</p>
      </Card>
      <Card>
        <table className="data">
          <thead><tr><th>{t('compat.koota')}</th><th></th><th>{t('compat.points')}</th></tr></thead>
          <tbody>
            {ak.kootas.map((k: Koota) => (
              <tr key={k.key}>
                <td>{t(`koota.${k.key}`)}</td>
                <td className="hint">{k.detail}</td>
                <td><span className="bar" style={{ ['--v' as string]: `${(k.score / k.max) * 100}%` }} aria-hidden="true" /> {k.score} / {k.max}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="hint">{ak.conventions}</p>
      </Card>
    </div>
  );
}

function WesternResult({ r }: { r: Record<string, any> }) {
  const { t } = useI18n();
  return (
    <div className="compat-grid">
      <Card title={t('compat.synastry')}>
        <div className="balance">
          <span className="bal">{t('compat.harmonious')} <b>{r.summary.harmonious}</b></span>
          <span className="bal">{t('compat.challenging')} <b>{r.summary.challenging}</b></span>
          <span className="bal">{t('compat.conjunctions')} <b>{r.summary.conjunctions}</b></span>
        </div>
        <ul className="aspect-list">
          {r.aspects.slice(0, 18).map((a: Aspect, i: number) => (
            <li key={i} className={`asp-${a.aspect}`}>
              <span>{r.people.person_a}'s {t(`planet.${a.a}`)} <em>{t(`aspect.${a.aspect}`)}</em> {r.people.person_b}'s {t(`planet.${a.b}`)}</span>
              <span className="mono">{a.orb.toFixed(1)}°</span>
            </li>
          ))}
        </ul>
      </Card>
      <Card title={t('compat.composite')}>
        <ul className="sky-list">
          {r.composite.map((p: { key: string; sign: string }) => (
            <li key={p.key}><span className="name">{t(`planet.${p.key}`)}</span><span className="pos">{SIGN_GLYPH[p.sign]} {t(`sign.${p.sign}`)}</span></li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
