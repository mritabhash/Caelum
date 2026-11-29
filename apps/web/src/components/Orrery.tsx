import { useId, useState } from 'react';
import type { PlanetPos } from '../../../../packages/shared/src/types';
import { PLANET_GLYPH, SIGN_GLYPH, SIGNS } from '../astro';
import { useI18n } from '../i18n';

/**
 * Current sky as a zodiac ring. Planet markers sit at their real
 * longitudes (0° Aries at the left); only the outer engraving drifts slowly.
 */
export function SkyRing({ positions, size = 280 }: { positions: PlanetPos[]; size?: number }) {
  const { t } = useI18n();
  const c = 150;
  const pt = (lon: number, r: number) => {
    const a = ((180 + lon) * Math.PI) / 180;
    return [c + r * Math.cos(a), c - r * Math.sin(a)] as const;
  };
  return (
    <svg viewBox="0 0 300 300" width={size} height={size} className="sky-ring" role="img"
      aria-label={positions.map((p) => `${t(`planet.${p.key}`)} ${t(`sign.${p.sign}`)}`).join(', ')}>
      <g className="drift">
        <circle cx={c} cy={c} r={142} className="ring-faint" strokeDasharray="1 5" />
        {Array.from({ length: 36 }, (_, i) => {
          const [x1, y1] = pt(i * 10, 142), [x2, y2] = pt(i * 10, 137);
          return <line key={i} x1={x1} y1={y1} x2={x2} y2={y2} className="tick-faint" />;
        })}
      </g>
      <circle cx={c} cy={c} r={130} className="ring" />
      <circle cx={c} cy={c} r={104} className="ring" />
      {SIGNS.map((s, i) => {
        const [x1, y1] = pt(i * 30, 104), [x2, y2] = pt(i * 30, 130);
        const [gx, gy] = pt(i * 30 + 15, 117);
        return (
          <g key={s}>
            <line x1={x1} y1={y1} x2={x2} y2={y2} className="ring" />
            <text x={gx} y={gy} className={`sign-glyph small el-${i % 4}`} textAnchor="middle" dominantBaseline="central">{SIGN_GLYPH[s]}</text>
          </g>
        );
      })}
      {[34, 52, 70, 88].map((r) => <circle key={r} cx={c} cy={c} r={r} className="orbit" />)}
      {positions.map((p, i) => {
        const r = 40 + (i % 4) * 16;
        const [x, y] = pt(p.longitude, r);
        const [tx, ty] = pt(p.longitude, 104);
        return (
          <g key={p.key}>
            <line x1={x} y1={y} x2={tx} y2={ty} className="planet-leader" />
            <circle cx={x} cy={y} r={8.5} className="sky-body" />
            <text x={x} y={y} className="sky-glyph" textAnchor="middle" dominantBaseline="central">{PLANET_GLYPH[p.key] ?? p.key[0]}</text>
          </g>
        );
      })}
      <circle cx={c} cy={c} r={7} className="earth" />
    </svg>
  );
}

/** Decorative orrery used on the welcome screen (purely ornamental, motion-safe). */
export function Orrery() {
  const id=useId(); const [selected,setSelected]=useState('');
  const bodies=[['Mercury','#a99a86',3,36],['Venus','#d6ae76',5,51],['Earth','#819bb3',5,67],['Mars','#bd8065',4,82],['Jupiter','#d6b18a',9,100],['Saturn','#c5b38d',7,121]] as const;
  return <svg viewBox="0 0 300 300" className="orrery" role="group" aria-label="Decorative interactive planetary system">
    <defs><radialGradient id={id+'sun'}><stop stopColor="#fff5c7"/><stop offset=".55" stopColor="#e5b66b"/><stop offset="1" stopColor="#a46b30"/></radialGradient><radialGradient id={id+'shade'} cx="28%" cy="28%" r="75%"><stop stopColor="#fff" stopOpacity=".48"/><stop offset=".55" stopColor="#000" stopOpacity="0"/><stop offset="1" stopColor="#000" stopOpacity=".75"/></radialGradient></defs>
    <circle cx="150" cy="150" r="15" fill={`url(#${id}sun)`} className="planet-object solar-body" tabIndex={0} role="button" aria-label="Sun" onClick={()=>setSelected('Sun')} onKeyDown={(e:{key:string})=>{if(e.key==='Enter'||e.key===' ')setSelected('Sun')}}/>
    {bodies.map(([name,color,r,orbit],i)=><g key={name}>
      <circle cx="150" cy="150" r={orbit} className="orbit"/>
      <g className="planet-spin" style={{transformOrigin:'150px 150px',animationDuration:`${22+i*19}s`,animationDelay:`-${i*13+5}s`}}>
        <g transform={`translate(${150+orbit} 150)`} className="planet-object" role="button" tabIndex={0} aria-label={name} onClick={()=>setSelected(name)} onKeyDown={(e:{key:string})=>{if(e.key==='Enter'||e.key===' ')setSelected(name)}}>
          <circle r={r+4} fill="transparent"/><circle r={r} fill={color}/><circle r={r} fill={`url(#${id}shade)`}/>{name==='Saturn'&&<ellipse rx={r*1.9} ry={r*.48} transform="rotate(-25)" fill="none" stroke="#d6bd8b" strokeWidth="1.4"/>}
        </g>
      </g>
    </g>)}
    <circle cx="150" cy="150" r="142" className="ring-faint" strokeDasharray="2 6"/>
    {selected&&<text x="150" y="287" fill="#f5efe3" fontSize="10" textAnchor="middle">{selected} · decorative orbit</text>}
  </svg>;
}
