import { useMemo, useState } from 'react';
import type { WesternChart } from '../../../../packages/shared/src/types';
import { HARD, HARMONIOUS, PLANET_GLYPH, SIGN_GLYPH, SIGNS } from '../astro';
import { useI18n } from '../i18n';

const C = 250; // centre
const R_OUT = 240, R_SIGN_IN = 205, R_PLANET = 168, R_ASPECT = 128;

/** Spread planets that sit within `min` degrees of each other along the ring. */
function spread(items: { key: string; lon: number }[], min = 7): Map<string, number> {
  const sorted = [...items].sort((a, b) => a.lon - b.lon);
  const pos = sorted.map((s) => s.lon);
  for (let pass = 0; pass < 6; pass++) {
    for (let i = 0; i < pos.length; i++) {
      const j = (i + 1) % pos.length;
      let gap = (pos[j] - pos[i] + 360) % 360;
      if (pos.length > 1 && gap < min) {
        const push = (min - gap) / 2;
        pos[i] -= push; pos[j] += push;
        gap = min;
      }
    }
  }
  return new Map(sorted.map((s, i) => [s.key, pos[i]]));
}

export function ChartWheel({ chart }: { chart: WesternChart }) {
  const { t } = useI18n();
  const [selected, setSelected] = useState('sun');
  const detail = chart.planets.find(p => p.key === selected);
  const asc = chart.angles?.ascendant.longitude ?? 0;
  // longitude -> screen angle: ascendant on the left (9 o'clock), signs counter-clockwise
  const ang = (lon: number) => ((180 + (lon - asc)) * Math.PI) / 180;
  const pt = (lon: number, r: number) => [C + r * Math.cos(ang(lon)), C - r * Math.sin(ang(lon))] as const;

  const bodies = chart.planets.filter((p) => p.key !== 'south_node');
  const placed = useMemo(() => spread(bodies.map((p) => ({ key: p.key, lon: p.longitude }))), [chart]);
  const lonOf = new Map(bodies.map((p) => [p.key, p.longitude]));

  return (
    <figure className="wheel">
      <svg viewBox="0 0 500 500" role="group" aria-labelledby="wheel-title wheel-desc">
        <title id="wheel-title">{t('chart.title')}</title>
        <desc id="wheel-desc">
          {bodies.map((p) => `${t(`planet.${p.key}`)} ${t(`sign.${p.sign}`)} ${p.dms}`).join(', ')}
        </desc>
        <g className="wheel-ornament">
          <circle cx={C} cy={C} r={R_OUT + 6} className="ring-faint" />
          {Array.from({ length: 72 }, (_, i) => {
            const [x1, y1] = pt(i * 5, R_OUT + 6), [x2, y2] = pt(i * 5, R_OUT + 2);
            return <line key={i} x1={x1} y1={y1} x2={x2} y2={y2} className="tick-faint" />;
          })}
        </g>
        <circle cx={C} cy={C} r={R_OUT} className="ring" />
        <circle cx={C} cy={C} r={R_SIGN_IN} className="ring" />
        <circle cx={C} cy={C} r={R_ASPECT} className="ring-faint" />
        {SIGNS.map((s, i) => {
          const [x1, y1] = pt(i * 30, R_SIGN_IN), [x2, y2] = pt(i * 30, R_OUT);
          const [gx, gy] = pt(i * 30 + 15, (R_OUT + R_SIGN_IN) / 2);
          return (
            <g key={s}>
              <line x1={x1} y1={y1} x2={x2} y2={y2} className="ring" />
              <text x={gx} y={gy} className={`sign-glyph el-${i % 4}`} textAnchor="middle" dominantBaseline="central">{SIGN_GLYPH[s]}</text>
            </g>
          );
        })}
        {Array.from({ length: 360 }, (_, d) => {
          const len = d % 10 === 0 ? 7 : d % 5 === 0 ? 4.5 : 2.2;
          const [x1, y1] = pt(d, R_SIGN_IN), [x2, y2] = pt(d, R_SIGN_IN - len);
          return <line key={d} x1={x1} y1={y1} x2={x2} y2={y2} className="tick" />;
        })}
        {chart.houses?.cusps.map((c) => {
          const angular = [1, 4, 7, 10].includes(c.house);
          const [x1, y1] = pt(c.longitude, R_ASPECT), [x2, y2] = pt(c.longitude, R_SIGN_IN - 8);
          const next = chart.houses!.cusps[c.house % 12].longitude;
          const mid = c.longitude + (((next - c.longitude) + 360) % 360) / 2;
          const [hx, hy] = pt(mid, R_ASPECT + 10);
          return (
            <g key={c.house}>
              <line x1={x1} y1={y1} x2={x2} y2={y2} className={angular ? 'cusp angular' : 'cusp'} />
              <text x={hx} y={hy} className="house-num" textAnchor="middle" dominantBaseline="central">{c.house}</text>
            </g>
          );
        })}
        {chart.angles && (['ascendant', 'midheaven'] as const).map((k) => {
          const [x, y] = pt(chart.angles![k].longitude, R_OUT + 16);
          return <text key={k} x={x} y={y} className="angle-label" textAnchor="middle" dominantBaseline="central">{k === 'ascendant' ? 'AC' : 'MC'}</text>;
        })}
        {chart.aspects.filter((a) => lonOf.has(a.a) && lonOf.has(a.b) && a.aspect !== 'conjunction').map((a, i) => {
          const [x1, y1] = pt(lonOf.get(a.a)!, R_ASPECT), [x2, y2] = pt(lonOf.get(a.b)!, R_ASPECT);
          const cls = HARMONIOUS.has(a.aspect) ? 'asp soft' : HARD.has(a.aspect) ? 'asp hard' : 'asp';
          return <line key={i} x1={x1} y1={y1} x2={x2} y2={y2} className={cls} style={{ opacity: (a.a === selected || a.b === selected) ? .95 : .14 }} />;
        })}
        {bodies.map((p) => {
          const shown = placed.get(p.key) ?? p.longitude;
          const [x, y] = pt(shown, R_PLANET);
          const [tx, ty] = pt(p.longitude, R_SIGN_IN - 8);
          const [lx, ly] = pt(shown, R_PLANET + 14);
          return (
            <g key={p.key} className={'planet' + (p.key === selected ? ' selected' : '')} role="button" tabIndex={0}
              aria-label={t('planet.'+p.key)} aria-pressed={p.key===selected} onClick={() => setSelected(p.key)}
              onKeyDown={(e: {key:string; preventDefault():void}) => {if(e.key==='Enter'||e.key===' '){e.preventDefault();setSelected(p.key);}}}>
              <circle cx={x} cy={y} r="16" className="planet-target" />
              <line x1={tx} y1={ty} x2={lx} y2={ly} className="planet-leader" />
              <text x={x} y={y} className="planet-glyph" textAnchor="middle" dominantBaseline="central">{PLANET_GLYPH[p.key]}</text>
              <text x={x} y={y + 15} className="planet-deg" textAnchor="middle">{Math.floor(p.degree_in_sign)}°{p.retrograde ? '℞' : ''}</text>
            </g>
          );
        })}
        <circle cx={C} cy={C} r={3} className="hub" />
      </svg>
      {detail && <figcaption className="planet-detail" aria-live="polite"><strong>{t('planet.'+detail.key)}</strong> {t('sign.'+detail.sign)} · {detail.dms}</figcaption>}
    </figure>
  );
}
