// Glyphs and display helpers. U+FE0E forces text (not emoji) presentation.
const T = '︎';

export const SIGN_GLYPH: Record<string, string> = {
  aries: '♈' + T, taurus: '♉' + T, gemini: '♊' + T, cancer: '♋' + T, leo: '♌' + T, virgo: '♍' + T,
  libra: '♎' + T, scorpio: '♏' + T, sagittarius: '♐' + T, capricorn: '♑' + T, aquarius: '♒' + T, pisces: '♓' + T,
};

export const PLANET_GLYPH: Record<string, string> = {
  sun: '☉', moon: '☽', mercury: '☿', venus: '♀' + T, mars: '♂' + T, jupiter: '♃', saturn: '♄',
  uranus: '♅', neptune: '♆', pluto: '♇', north_node: '☊', south_node: '☋', rahu: '☊', ketu: '☋',
};

export const VEDIC_ABBR: Record<string, string> = {
  sun: 'Su', moon: 'Mo', mars: 'Ma', mercury: 'Me', jupiter: 'Ju', venus: 'Ve', saturn: 'Sa', rahu: 'Ra', ketu: 'Ke',
  uranus: 'Ur', neptune: 'Ne', pluto: 'Pl',
};

export const SIGNS = ['aries', 'taurus', 'gemini', 'cancer', 'leo', 'virgo', 'libra', 'scorpio', 'sagittarius',
  'capricorn', 'aquarius', 'pisces'] as const;

export const HARMONIOUS = new Set(['trine', 'sextile']);
export const HARD = new Set(['square', 'opposition', 'quincunx']);

export function phaseGlyph(phase: string): string {
  return ({ new_moon: '●', waxing_crescent: '◔', first_quarter: '◑', waxing_gibbous: '◕', full_moon: '○',
    waning_gibbous: '◕', last_quarter: '◐', waning_crescent: '◔' } as Record<string, string>)[phase] ?? '○';
}

export function offsetLabel(h: number): string {
  const sign = h < 0 ? '−' : '+';
  const a = Math.abs(h);
  const hh = Math.floor(a);
  const mm = Math.round((a - hh) * 60);
  return `${sign}${String(hh).padStart(2, '0')}:${String(mm).padStart(2, '0')}`;
}
