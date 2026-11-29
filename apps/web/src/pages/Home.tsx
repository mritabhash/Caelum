import { useEffect, useState } from 'react';
import { api } from '../../../../packages/shared/src/api';
import type { AstroEvent, Insight, Sky } from '../../../../packages/shared/src/types';
import { PLANET_GLYPH, SIGN_GLYPH, phaseGlyph } from '../astro';
import { ArtSlot } from '../components/ArtSlot';
import { SkyRing } from '../components/Orrery';
import { Card, ErrorNote, Segmented, Spinner } from '../components/ui';
import { useI18n } from '../i18n';
import { useApp } from '../state';

function greetingKey(): string {
  const h = new Date().getHours();
  return h < 12 ? 'home.greeting.morning' : h < 18 ? 'home.greeting.afternoon' : 'home.greeting.evening';
}

export function eventLabel(e: AstroEvent, t: (k: string, v?: Record<string, string | number>) => string): string {
  const sign = t(`sign.${e.sign}`);
  if (e.type === 'lunation') return t('event.lunation', { phase: t(`phase.${e.phase}`), sign });
  if (e.type === 'ingress') return t('event.ingress', { body: t(`planet.${e.body}`), sign });
  return t(e.direction === 'retrograde' ? 'event.station_retrograde' : 'event.station_direct', { body: t(`planet.${e.body}`), sign });
}

export function Home() {
  const { t, fmtDate } = useI18n();
  const app = useApp();
  const profile = app.primary;
  const [insight, setInsight] = useState<Insight | null>(null);
  const [sky, setSky] = useState<Sky | null>(null);
  const [events, setEvents] = useState<AstroEvent[] | null>(null);
  const [error, setError] = useState('');

  const load = () => {
    setError('');
    setInsight(null);
    if (profile) api.insight(profile.id, app.tradition).then(setInsight).catch((e) => setError(e.message));
    api.sky(app.tradition).then(setSky).catch((e) => setError(e.message));
    api.events(app.tradition, 21).then((r) => setEvents(r.events.slice(0, 6))).catch(() => setEvents([]));
  };
  useEffect(load, [profile?.id, app.tradition]);

  const name = (profile?.relation === 'self' ? profile.name : app.user?.display_name) ?? '';
  return (
    <main className="page home" id="main">
      <header className="page-head">
        <div>
          <p className="eyebrow">{fmtDate(new Date().toISOString(), { weekday: 'long', day: 'numeric', month: 'long' })}</p>
          <h1 className="display-sm">{name ? t(greetingKey(), { name }) : t('app.tagline')}</h1>
        </div>
        <Segmented label={t('chat.tradition')} value={app.tradition} onChange={app.setTradition}
          options={[{ value: 'western', label: t('common.western') }, { value: 'vedic', label: t('common.vedic') }]} />
      </header>
      {error && <ErrorNote message={error} onRetry={load} />}

      <div className="home-grid">
        <Card title={t('home.insight')} className="insight">
          {!profile ? (
            <div className="empty">
              <p>{t('home.no_profile')}</p>
              <a className="btn btn-primary" href="#/onboarding">{t('home.add_profile')}</a>
            </div>
          ) : insight ? (
            <>
              <p className="insight-phase">
                <span className="phase-glyph" aria-hidden="true">{phaseGlyph(insight.data.phase)}</span>
                {t(`phase.${insight.data.phase}`)} · {t('chart.moon')} {SIGN_GLYPH[insight.data.moon_sign]} {t(`sign.${insight.data.moon_sign}`)}
              </p>
              <p className="insight-text">{insight.text}</p>
              <p className="hint">{insight.basis} {insight.disclaimer}</p>
            </>
          ) : <Spinner />}
        </Card>

        <Card title={t('home.sky')} className="sky">
          {sky ? (
            <div className="sky-wrap">
              <SkyRing positions={sky.positions} />
              <ul className="sky-list">
                {sky.positions.map((p) => (
                  <li key={p.key}>
                    <span className="glyph" aria-hidden="true">{PLANET_GLYPH[p.key]}</span>
                    <span className="name">{t(`planet.${p.key}`)}</span>
                    <span className="pos">{SIGN_GLYPH[p.sign]} {Math.floor(p.degree_in_sign)}°{p.retrograde ? ' ℞' : ''}</span>
                  </li>
                ))}
              </ul>
            </div>
          ) : <Spinner />}
        </Card>

        <Card title={t('home.upcoming')} className="upcoming">
          {events === null ? <Spinner /> : events.length === 0 ? <p className="hint">{t('home.no_events')}</p> : (
            <ol className="timeline">
              {events.map((e) => (
                <li key={e.at + e.type + (e.body ?? '')}>
                  <time dateTime={e.at}>{fmtDate(e.at, { day: 'numeric', month: 'short' })}</time>
                  <span>{eventLabel(e, t)}</span>
                </li>
              ))}
            </ol>
          )}
        </Card>

        <div className="home-links">
          <a className="link-card" href="#/chat">
            <ArtSlot slot="astrologer-portrait" decorative className="thumb" />
            <span><strong>{t('home.ask')}</strong><small>{t('home.ask_body')}</small></span>
          </a>
          {profile && (
            <a className="link-card" href={`#/chart/${profile.id}`}>
              <ArtSlot slot="chart-frame" decorative className="thumb" />
              <span><strong>{t('home.your_chart')}</strong><small>{profile.name} · {profile.place_label}</small></span>
            </a>
          )}
          <a className="link-card" href={app.profiles.length >= 2 ? '#/compatibility' : '#/profiles'}>
            <ArtSlot slot="compat-emblem" decorative className="thumb" />
            <span><strong>{t('home.compat')}</strong><small>{app.profiles.length >= 2 ? t('home.compat_go') : t('home.compat_add')}</small></span>
          </a>
        </div>
      </div>
    </main>
  );
}
