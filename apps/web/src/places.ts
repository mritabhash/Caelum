import rows from '../../../services/engine/caelum_engine/places.csv';
import type { Place } from '../../../packages/shared/src/types';

const places: Place[] = rows.trim().split(/\r?\n/).slice(1).map((row) => {
  const [name, admin, country, lat, lon, timezone] = row.split('|');
  const label = [...new Set([name, admin, country])].join(', ');
  return { name, admin, country, latitude: Number(lat), longitude: Number(lon), timezone, label };
});

export const localZones = [...new Set(['UTC', ...BUILT_IN_ZONES, ...places.map(p => p.timezone)])].sort();

export function searchPlaces(input: string): Place[] {
  const query = input.trim().toLowerCase();
  return places.filter(p => p.label.toLowerCase().includes(query) ||
    (p.name === 'Kolkata' && 'calcutta'.startsWith(query))).slice(0, 8);
}
