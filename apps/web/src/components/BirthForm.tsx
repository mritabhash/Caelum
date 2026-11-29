import { useEffect, useState } from 'react';
import { api } from '../../../../packages/shared/src/api';
import type { BirthProfileInput, Place, Relation, TimeAccuracy } from '../../../../packages/shared/src/types';
import { useI18n } from '../i18n';
import { localZones, searchPlaces } from '../places';
import { Field } from './ui';

export const EMPTY_BIRTH: BirthProfileInput = {
  name: '', relation: 'self', birth_date: '', birth_time: '12:00', time_accuracy: 'exact', uncertainty_minutes: 30,
  place_label: null, latitude: NaN, longitude: NaN, timezone: '',
};

export function PlaceSearch({ value, onPick }: { value: BirthProfileInput; onPick: (p: Partial<BirthProfileInput>) => void }) {
  const { t } = useI18n();
  const [q, setQ] = useState(value.place_label ?? '');
  const [results, setResults] = useState<Place[]>([]);
  const [open, setOpen] = useState(false);
  const [manual, setManual] = useState(false);
  const [zones, setZones] = useState<string[]>(localZones);
  const [active, setActive] = useState(0);

  useEffect(() => {
    if (!open || q.trim().length < 2) { setResults([]); return; }
    let current = true;
    const h = setTimeout(async () => {
      let matches = searchPlaces(q);
      if (!STATIC_PAGES) {
        const response = await api.geoSearch(q).catch(() => null);
        if (response?.results.length) matches = response.results;
      }
      if (current) { setResults(matches); setActive(0); }
    }, 180);
    return () => { current = false; clearTimeout(h); };
  }, [q, open]);

  useEffect(() => { if (manual && !STATIC_PAGES) api.timezones().then((r) => setZones([...new Set([...r.timezones, ...localZones])].sort())).catch(() => {}); }, [manual]);

  const pick = (p: Place) => {
    setQ(p.label); setOpen(false);
    onPick({ place_label: p.label, latitude: p.latitude, longitude: p.longitude, timezone: p.timezone });
  };

  return (
    <div className="place-search">
      <Field id="place" label={t('onb.place.label')}>
        <div className="combo">
          <input id="place" type="text" autoComplete="off" role="combobox" aria-expanded={open && results.length > 0}
            aria-controls="place-list" aria-autocomplete="list" placeholder={t('onb.place.placeholder')} value={q}
            onChange={(e: { target: HTMLInputElement }) => { setQ(e.target.value); setOpen(true); }}
            onKeyDown={(e: { key: string; preventDefault(): void }) => {
              if (e.key === 'ArrowDown') { e.preventDefault(); setActive((a) => Math.min(a + 1, results.length - 1)); }
              if (e.key === 'ArrowUp') { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
              if (e.key === 'Enter' && results[active]) { e.preventDefault(); pick(results[active]); }
              if (e.key === 'Escape') setOpen(false);
            }} />
          {open && results.length > 0 && (
            <ul id="place-list" role="listbox" className="combo-list">
              {results.map((r, i) => (
                <li key={r.label} role="option" aria-selected={i === active} className={i === active ? 'active' : ''}
                  onMouseDown={(e: { preventDefault(): void }) => { e.preventDefault(); pick(r); }}>
                  <span>{r.name}</span><small>{r.admin !== r.name ? `${r.admin}, ` : ''}{r.country}</small>
                </li>
              ))}
            </ul>
          )}
        </div>
      </Field>
      {open && q.trim().length >= 2 && results.length === 0 && <p className="hint">{t('onb.place.none')}</p>}
      {!Number.isNaN(value.latitude) && !manual && (
        <p className="hint mono">{value.latitude.toFixed(4)}, {value.longitude.toFixed(4)} · {value.timezone}</p>
      )}
      <button type="button" className="btn btn-link" onClick={() => setManual(!manual)} aria-expanded={manual}>
        {t('onb.place.manual')}
      </button>
      {manual && (
        <div className="grid-2">
          <Field id="plabel" label={t('onb.place.label_manual')}>
            <input id="plabel" value={value.place_label ?? ''} onChange={(e: { target: HTMLInputElement }) => onPick({ place_label: e.target.value })} />
          </Field>
          <Field id="tz" label={t('onb.place.timezone')}>
            <select id="tz" value={value.timezone} onChange={(e: { target: HTMLSelectElement }) => onPick({ timezone: e.target.value })}>
              <option value="">—</option>
              {zones.map((z) => <option key={z} value={z}>{z.replace(/_/g, ' ')}</option>)}
            </select>
          </Field>
          <Field id="lat" label={t('onb.place.latitude')}>
            <input id="lat" type="number" step="0.0001" min="-90" max="90" value={Number.isNaN(value.latitude) ? '' : value.latitude}
              onChange={(e: { target: HTMLInputElement }) => onPick({ latitude: parseFloat(e.target.value) })} />
          </Field>
          <Field id="lon" label={t('onb.place.longitude')}>
            <input id="lon" type="number" step="0.0001" min="-180" max="180" value={Number.isNaN(value.longitude) ? '' : value.longitude}
              onChange={(e: { target: HTMLInputElement }) => onPick({ longitude: parseFloat(e.target.value) })} />
          </Field>
        </div>
      )}
    </div>
  );
}

export function TimeFields({ value, set }: { value: BirthProfileInput; set: (p: Partial<BirthProfileInput>) => void }) {
  const { t } = useI18n();
  const acc: TimeAccuracy[] = ['exact', 'approximate', 'unknown'];
  return (
    <>
      <fieldset className="field">
        <legend>{t('onb.accuracy.label')}</legend>
        <div className="radio-stack">
          {acc.map((a) => (
            <label key={a} className={`radio ${value.time_accuracy === a ? 'on' : ''}`}>
              <input type="radio" name="accuracy" value={a} checked={value.time_accuracy === a}
                onChange={() => set({ time_accuracy: a, birth_time: a === 'unknown' ? null : value.birth_time ?? '12:00' })} />
              {t(`onb.accuracy.${a}`)}
            </label>
          ))}
        </div>
      </fieldset>
      {value.time_accuracy !== 'unknown' ? (
        <div className="grid-2">
          <Field id="btime" label={t('onb.time.label')}>
            <input id="btime" type="time" required value={value.birth_time ?? ''} onChange={(e: { target: HTMLInputElement }) => set({ birth_time: e.target.value })} />
          </Field>
          {value.time_accuracy === 'approximate' && (
            <Field id="unc" label={t('onb.accuracy.uncertainty')}>
              <input id="unc" type="number" min="5" max="720" step="5" value={value.uncertainty_minutes}
                onChange={(e: { target: HTMLInputElement }) => set({ uncertainty_minutes: parseInt(e.target.value || '0', 10) })} />
            </Field>
          )}
        </div>
      ) : <p className="note">{t('onb.accuracy.unknown_note')}</p>}
    </>
  );
}

export function birthIsComplete(v: BirthProfileInput): boolean {
  return !!v.name.trim() && /^\d{4}-\d{2}-\d{2}$/.test(v.birth_date) && !Number.isNaN(v.latitude) &&
    !Number.isNaN(v.longitude) && !!v.timezone && (v.time_accuracy === 'unknown' || !!v.birth_time);
}

/** Compact single-page form (used in Profiles). Onboarding uses the same parts step by step. */
export function BirthForm({ initial, onSubmit, submitLabel, busy }:
  { initial?: BirthProfileInput; onSubmit: (v: BirthProfileInput) => void; submitLabel: string; busy?: boolean }) {
  const { t } = useI18n();
  const [v, setV] = useState<BirthProfileInput>(initial ?? { ...EMPTY_BIRTH, relation: 'partner' });
  const set = (p: Partial<BirthProfileInput>) => setV((o) => ({ ...o, ...p }));
  const rel: Relation[] = ['self', 'partner', 'family', 'friend', 'other'];
  const today = new Date().toISOString().slice(0, 10);
  return (
    <form className="stack" onSubmit={(e: { preventDefault(): void }) => { e.preventDefault(); if (birthIsComplete(v)) onSubmit(v); }}>
      <div className="grid-2">
        <Field id="pname" label={t('auth.name')}>
          <input id="pname" required maxLength={80} value={v.name} onChange={(e: { target: HTMLInputElement }) => set({ name: e.target.value })} />
        </Field>
        <Field id="prel" label={t('profiles.relation')}>
          <select id="prel" value={v.relation} onChange={(e: { target: HTMLSelectElement }) => set({ relation: e.target.value as Relation })}>
            {rel.map((r) => <option key={r} value={r}>{t(`relation.${r}`)}</option>)}
          </select>
        </Field>
      </div>
      <Field id="pdate" label={t('onb.date.label')}>
        <input id="pdate" type="date" required min="1800-01-01" max={today} value={v.birth_date}
          onChange={(e: { target: HTMLInputElement }) => set({ birth_date: e.target.value })} />
      </Field>
      <TimeFields value={v} set={set} />
      <PlaceSearch value={v} onPick={set} />
      <button className="btn btn-primary" disabled={!birthIsComplete(v) || busy}>{submitLabel}</button>
    </form>
  );
}
