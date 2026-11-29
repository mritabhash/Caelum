import { useEffect, useState } from 'react';
import { api } from '../../../../packages/shared/src/api';
import type { Chart, DashaPeriod, VedicChart, WesternChart } from '../../../../packages/shared/src/types';
import { PLANET_GLYPH, SIGN_GLYPH, offsetLabel } from '../astro';
import { ChartWheel } from '../components/ChartWheel';
import { NorthIndian, SouthIndian } from '../components/Kundli';
import { Card, ErrorNote, Segmented, Spinner } from '../components/ui';
import { useI18n } from '../i18n';
import { go, useApp } from '../state';

export function ChartPage({ profileId }: { profileId?: string }) {
  const { t } = useI18n();
  const app = useApp();
  const profile = app.profiles.find((p) => p.id === profileId) ?? app.primary;
  const [chart, setChart] = useState<Chart | null>(null);
  const [error, setError] = useState('');
  const prefs = app.user?.preferences;
  const [houseSystem, setHouseSystem] = useState(prefs?.house_system ?? 'placidus');

  const load = () => {
    if (!profile) return;
    setChart(null); setError('');
    api.chart(profile.id, { system: app.tradition, house_system: houseSystem, ayanamsa: prefs?.ayanamsa })
      .then(setChart).catch((e) => setError(e.message));
  };
  useEffect(load, [profile?.id, app.tradition, houseSystem]);

  if (!profile) {
    return <main className="page" id="main"><Card><p>{t('home.no_profile')}</p><a className="btn btn-primary" href="#/onboarding">{t('home.add_profile')}</a></Card></main>;
  }
  return (
    <main className="page chart-page" id="main">
      <header className="page-head">
        <div>
          <p className="eyebrow">{t('chart.title')}</p>
          <h1 className="display-sm">{profile.name}</h1>
        </div>
        <div className="head-controls">
          {app.profiles.length > 1 && (
            <select aria-label={t('chat.profile')} value={profile.id} onChange={(e: { target: HTMLSelectElement }) => go(`/chart/${e.target.value}`)}>
              {app.profiles.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
          )}
          <Segmented label={t('chat.tradition')} value={app.tradition} onChange={app.setTradition}
            options={[{ value: 'western', label: t('common.western') }, { value: 'vedic', label: t('common.vedic') }]} />
        </div>
      </header>
      {error && <ErrorNote message={error} onRetry={load} />}
      {!chart ? <Spinner /> : (
        <ChartDetails chart={chart} houseSystem={houseSystem} setHouseSystem={setHouseSystem} />
      )}
    </main>
  );
}

export function ChartDetails({ chart, houseSystem, setHouseSystem }: { chart: Chart; houseSystem: string; setHouseSystem: (s: 'placidus' | 'whole_sign' | 'equal') => void }) {
  const { t } = useI18n();
  return (        <>
          <BirthLine chart={chart} />
          {chart.reliability.unavailable.length > 0 && (
            <p className="note">{t('chart.unavailable', { items: chart.reliability.unavailable.map((x) => x.replace(/_/g, ' ')).join(', ') })}</p>
          )}
          {chart.reliability.warnings.map((w) => <p key={w} className="note">{w}</p>)}
          {chart.system === 'western'
            ? <Western chart={chart} houseSystem={houseSystem} setHouseSystem={setHouseSystem} />
            : <Vedic chart={chart} />}
          <p className="hint calc-note">{t('chart.calc_note', { provider: chart.ephemeris.provider, accuracy: chart.ephemeris.accuracy })}</p>
        </>);
}

function BirthLine({ chart }: { chart: Chart }) {
  const { t, fmtDate } = useI18n();
  const local = chart.birth.local_time;
  const time = chart.reliability.time_accuracy === 'unknown' ? t('chart.time_unknown') : local.slice(11, 16);
  return (
    <p className="birth-line">
      {t('chart.born', { date: fmtDate(local.slice(0, 10) + 'T12:00:00'), time, place: chart.birth.place ?? `${chart.birth.latitude}, ${chart.birth.longitude}` })}
      {' · '}{t('chart.offset', { offset: offsetLabel(chart.birth.utc_offset_hours) })}
      {chart.system === 'vedic' && ` · ${t('chart.ayanamsa')} ${t(`ayanamsa.${chart.options.ayanamsa}`)} ${chart.options.ayanamsa_value.toFixed(4)}°`}
    </p>
  );
}

function Western({ chart, houseSystem, setHouseSystem }: { chart: WesternChart; houseSystem: string; setHouseSystem: (s: 'placidus' | 'whole_sign' | 'equal') => void }) {
  const { t } = useI18n();
  const [tab, setTab] = useState<'planets' | 'houses' | 'aspects'>('planets');
  const bt = chart.big_three;
  return (
    <div className="chart-layout">
      <div className="chart-visual">
        <div className="big-three">
          {(['sun', 'moon', 'rising'] as const).map((k) => (
            <div key={k}><small>{t(k === 'rising' ? 'chart.rising' : `chart.${k}`)}</small>
              <strong>{bt[k] ? `${SIGN_GLYPH[bt[k]!]} ${t(`sign.${bt[k]}`)}` : '—'}</strong></div>
          ))}
        </div>
        <ChartWheel chart={chart} />
        {chart.houses && (
          <label className="inline-select">{t('chart.house_system')}
            <select value={houseSystem} onChange={(e: { target: HTMLSelectElement }) => setHouseSystem(e.target.value as 'placidus')}>
              {['placidus', 'whole_sign', 'equal'].map((h) => <option key={h} value={h}>{t(`house.${h}`)}</option>)}
            </select>
          </label>
        )}
      </div>
      <Card className="chart-tables">
        <Segmented label={t('chart.title')} value={tab} onChange={setTab}
          options={[{ value: 'planets', label: t('chart.planets') }, ...(chart.houses ? [{ value: 'houses' as const, label: t('chart.houses') }] : []),
            { value: 'aspects', label: t('chart.aspects') }]} />
        {tab === 'planets' && (
          <table className="data">
            <thead><tr><th>{t('chart.planet')}</th><th>{t('chart.sign')}</th><th>{t('chart.degree')}</th>{chart.houses && <th>{t('chart.house')}</th>}</tr></thead>
            <tbody>
              {chart.planets.map((p) => (
                <tr key={p.key}>
                  <td><span className="glyph" aria-hidden="true">{PLANET_GLYPH[p.key]}</span> {t(`planet.${p.key}`)}{p.retrograde && p.key !== 'north_node' && p.key !== 'south_node' && <abbr title={t('chart.retrograde')}> ℞</abbr>}</td>
                  <td>{SIGN_GLYPH[p.sign]} {t(`sign.${p.sign}`)}</td>
                  <td className="mono">{p.dms}</td>
                  {chart.houses && <td>{p.house}</td>}
                </tr>
              ))}
              {chart.angles && (['ascendant', 'midheaven'] as const).map((k) => (
                <tr key={k} className="angle-row">
                  <td>{t(`planet.${k}`)}</td><td>{SIGN_GLYPH[chart.angles![k].sign]} {t(`sign.${chart.angles![k].sign}`)}</td>
                  <td className="mono">{chart.angles![k].dms}</td>{chart.houses && <td>{k === 'ascendant' ? 1 : 10}</td>}
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {tab === 'houses' && chart.houses && (
          <table className="data">
            <thead><tr><th>{t('chart.house')}</th><th>{t('chart.sign')}</th><th>{t('chart.degree')}</th></tr></thead>
            <tbody>{chart.houses.cusps.map((c) => (
              <tr key={c.house}><td>{c.house}</td><td>{SIGN_GLYPH[c.sign]} {t(`sign.${c.sign}`)}</td><td className="mono">{c.dms}</td></tr>
            ))}</tbody>
          </table>
        )}
        {tab === 'aspects' && (
          <ul className="aspect-list">
            {chart.aspects.slice(0, 24).map((a, i) => (
              <li key={i} className={`asp-${a.aspect}`}>
                <span>{t(`planet.${a.a}`)} <em>{t(`aspect.${a.aspect}`)}</em> {t(`planet.${a.b}`)}</span>
                <span className="mono">{a.orb.toFixed(1)}°{a.applying === true ? ' a' : a.applying === false ? ' s' : ''}</span>
              </li>
            ))}
          </ul>
        )}
        <div className="balance">
          <small>{t('chart.balance')}</small>
          {Object.entries(chart.balance.elements).map(([k, n]) => (
            <span key={k} className={`bal el-${k}`}>{t(`element.${k}`)} <b>{n}</b></span>
          ))}
        </div>
      </Card>
    </div>
  );
}

function Vedic({ chart }: { chart: VedicChart }) {
  const { t, fmtDate } = useI18n();
  const [style, setStyle] = useState<'north' | 'south'>('north');
  const [div, setDiv] = useState<'rashi' | 'navamsa'>('rashi');
  const [openMd, setOpenMd] = useState<string | null>(chart.current_dasha?.mahadasha ?? null);
  const retro = new Set(chart.grahas.filter((g) => g.retrograde && g.key !== 'rahu' && g.key !== 'ketu').map((g) => g.key));
  const cells = div === 'rashi' ? chart.rashi_chart : chart.navamsa_chart;
  const lagnaIdx = cells.find((c) => c.is_lagna)?.sign_index;
  const now = new Date().toISOString();
  const title = div === 'rashi' ? t('chart.rashi') : t('chart.navamsa');
  return (
    <div className="chart-layout">
      <div className="chart-visual">
        <div className="big-three">
          <div><small>{t('chart.lagna')}</small><strong>{chart.lagna ? `${chart.lagna.rashi}` : '—'}</strong></div>
          <div><small>{t('chart.moon')}</small><strong>{chart.moon_sign.rashi}</strong></div>
          <div><small>{t('chart.janma')}</small><strong>{chart.janma_nakshatra.name} {chart.janma_nakshatra.pada}</strong></div>
        </div>
        <div className="kundli-controls">
          <Segmented label="layout" value={style} onChange={setStyle} options={[{ value: 'north', label: t('chart.north') }, { value: 'south', label: t('chart.south') }]} />
          <Segmented label="division" value={div} onChange={setDiv} options={[{ value: 'rashi', label: 'D1' }, { value: 'navamsa', label: 'D9' }]} />
        </div>
        {style === 'north' && lagnaIdx !== undefined
          ? <NorthIndian cells={cells} lagnaIndex={lagnaIdx} retro={retro} title={title} />
          : <SouthIndian cells={cells} retro={retro} title={title} />}
      </div>
      <div className="stack">
        <Card>
          <table className="data">
            <thead><tr><th>{t('chart.planet')}</th><th>{t('chart.rashi')}</th><th>{t('chart.degree')}</th><th>{t('chart.nakshatra')}</th>{chart.bhavas && <th>{t('chart.house')}</th>}</tr></thead>
            <tbody>
              {chart.lagna && (
                <tr className="angle-row"><td>{t('chart.lagna')}</td><td>{chart.lagna.rashi}</td><td className="mono">{chart.lagna.dms}</td>
                  <td>{chart.lagna.nakshatra.name} {chart.lagna.nakshatra.pada}</td><td>1</td></tr>
              )}
              {chart.grahas.map((g) => (
                <tr key={g.key}>
                  <td><span className="glyph" aria-hidden="true">{PLANET_GLYPH[g.key]}</span> {t(`planet.${g.key}`)}{retro.has(g.key) && <abbr title={t('chart.retrograde')}> ℞</abbr>}
                    {g.dignity && <span className="tag">{t(`dignity.${g.dignity}`)}</span>}</td>
                  <td>{g.rashi}</td><td className="mono">{g.dms}</td>
                  <td>{g.nakshatra.name} {g.nakshatra.pada}</td>{chart.bhavas && <td>{g.house}</td>}
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
        <Card title={t('chart.dasha')}>
          {chart.current_dasha && (
            <p className="lede small">{t('chart.dasha_current')}: <strong>{t(`planet.${chart.current_dasha.mahadasha}`)}</strong>
              {chart.current_dasha.antardasha && <> / {t(`planet.${chart.current_dasha.antardasha}`)}</>}
              {' '}<span className="hint">{t('chart.dasha_until', { date: fmtDate(chart.current_dasha.antardasha_end ?? chart.current_dasha.mahadasha_end) })}</span></p>
          )}
          <ol className="dasha">
            {chart.dasha.mahadashas.map((md: DashaPeriod) => {
              const current = md.start <= now && now < md.end;
              return (
                <li key={md.lord + md.start} className={current ? 'current' : md.end < now ? 'past' : ''}>
                  <button className="dasha-row" aria-expanded={openMd === md.lord} onClick={() => setOpenMd(openMd === md.lord ? null : md.lord)}>
                    <span>{t(`planet.${md.lord}`)}</span>
                    <span className="mono">{md.start.slice(0, 4)}–{md.end.slice(0, 4)}</span>
                  </button>
                  {openMd === md.lord && (
                    <ul className="antar">{md.antardashas?.map((ad) => (
                      <li key={ad.start} className={ad.start <= now && now < ad.end ? 'current' : ''}>
                        <span>{t(`planet.${ad.lord}`)}</span><span className="mono">{fmtDate(ad.start, { month: 'short', year: 'numeric' })} – {fmtDate(ad.end, { month: 'short', year: 'numeric' })}</span>
                      </li>))}</ul>
                  )}
                </li>
              );
            })}
          </ol>
        </Card>
        <Card title={t('chart.panchang')}>
          <dl className="kv">
            <dt>Tithi</dt><dd>{chart.panchang.tithi.name} ({chart.panchang.tithi.paksha === 'shukla' ? 'Shukla' : 'Krishna'})</dd>
            <dt>{t('chart.nakshatra')}</dt><dd>{chart.panchang.nakshatra.name}</dd>
            <dt>Yoga</dt><dd>{chart.panchang.yoga.name}</dd>
            <dt>Karana</dt><dd>{chart.panchang.karana.name}</dd>
            <dt>Vara</dt><dd>{chart.panchang.vara.name}</dd>
          </dl>
        </Card>
        <Card title={t('chart.manglik')}>
          <p>{t(chart.manglik.is_manglik ? 'chart.manglik_yes' : 'chart.manglik_no', { ref: chart.manglik.reference })}</p>
          {chart.manglik.mitigating_factors.map((m) => <p key={m} className="hint">{m}</p>)}
          <p className="hint">{chart.manglik.note}</p>
        </Card>
      </div>
    </div>
  );
}
