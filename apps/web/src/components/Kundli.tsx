import type { ChartCell } from '../../../../packages/shared/src/types';
import { VEDIC_ABBR } from '../astro';
import { useI18n } from '../i18n';

const NORTH_CENTERS: [number, number][] = [
  [150, 82], [75, 36], [36, 75], [82, 150], [36, 225], [75, 264],
  [150, 218], [225, 264], [264, 225], [218, 150], [264, 75], [225, 36],
];

function Occupants({ x, y, keys, retro }: { x: number; y: number; keys: string[]; retro: Set<string> }) {
  const rows: string[][] = [];
  keys.forEach((k, i) => { (rows[Math.floor(i / 3)] ??= []).push(k); });
  return (
    <>
      {rows.map((row, r) => (
        <text key={r} x={x} y={y + r * 15 - ((rows.length - 1) * 15) / 2} className="k-planet" textAnchor="middle" dominantBaseline="central">
          {row.map((k) => (VEDIC_ABBR[k] ?? k) + (retro.has(k) ? 'ʳ' : '')).join(' ')}
        </text>
      ))}
    </>
  );
}

/** North Indian (diamond) layout: houses fixed, signs rotate with the Lagna. */
export function NorthIndian({ cells, lagnaIndex, retro, title }: { cells: ChartCell[]; lagnaIndex: number; retro: Set<string>; title: string }) {
  const { t } = useI18n();
  return (
    <svg viewBox="-4 -4 308 308" className="kundli" role="img" aria-label={title}>
      <rect x="0" y="0" width="300" height="300" className="k-line" />
      <line x1="0" y1="0" x2="300" y2="300" className="k-line" />
      <line x1="300" y1="0" x2="0" y2="300" className="k-line" />
      <polygon points="150,0 300,150 150,300 0,150" className="k-line" />
      {NORTH_CENTERS.map(([x, y], h) => {
        const signIdx = (lagnaIndex + h) % 12;
        const cell = cells[signIdx];
        const numPos: [number, number] = h === 0 ? [150, 128] : [x + (150 - x) * 0.42, y + (150 - y) * 0.42];
        return (
          <g key={h}>
            <text x={numPos[0]} y={numPos[1]} className={h === 0 ? 'k-sign k-lagna' : 'k-sign'} textAnchor="middle" dominantBaseline="central">{signIdx + 1}</text>
            <Occupants x={x} y={y} keys={cell.occupants} retro={retro} />
          </g>
        );
      })}
      <title>{t('chart.lagna')}</title>
    </svg>
  );
}

const SOUTH_POS: [number, number][] = [
  [0, 1], [0, 2], [0, 3], [1, 3], [2, 3], [3, 3], [3, 2], [3, 1], [3, 0], [2, 0], [1, 0], [0, 0],
]; // row, col for Aries..Pisces

/** South Indian layout: signs fixed, Lagna marked with a diagonal. */
export function SouthIndian({ cells, retro, title }: { cells: ChartCell[]; retro: Set<string>; title: string }) {
  const { t } = useI18n();
  const s = 75;
  return (
    <svg viewBox="-4 -4 308 308" className="kundli" role="img" aria-label={title}>
      {cells.map((c, i) => {
        const [r, col] = SOUTH_POS[i];
        const x = col * s, y = r * s;
        return (
          <g key={c.sign}>
            <rect x={x} y={y} width={s} height={s} className="k-line" />
            {c.is_lagna && <line x1={x} y1={y + 18} x2={x + 18} y2={y} className="k-lagna-mark" />}
            <text x={x + s - 6} y={y + 12} className="k-sign-name" textAnchor="end">{t(`sign.${c.sign}`).slice(0, 3)}</text>
            <Occupants x={x + s / 2} y={y + s / 2 + 6} keys={c.occupants} retro={retro} />
          </g>
        );
      })}
      <text x="150" y="146" className="k-center" textAnchor="middle">{title}</text>
    </svg>
  );
}
