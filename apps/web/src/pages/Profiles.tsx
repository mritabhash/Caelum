import { useState } from 'react';
import { api } from '../../../../packages/shared/src/api';
import type { BirthProfile, BirthProfileInput } from '../../../../packages/shared/src/types';
import { BirthForm } from '../components/BirthForm';
import { Card, Dialog, ErrorNote } from '../components/ui';
import { useI18n } from '../i18n';
import { useApp } from '../state';

export function Profiles() {
  const { t, fmtDate } = useI18n();
  const app = useApp();
  const [adding, setAdding] = useState(app.profiles.length === 0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [toDelete, setToDelete] = useState<BirthProfile | null>(null);

  const create = async (v: BirthProfileInput) => {
    setBusy(true); setError('');
    try { await api.createProfile(v); await app.refresh(); setAdding(false); }
    catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };
  const makePrimary = async (p: BirthProfile) => {
    const { id: _id, created_at: _c, updated_at: _u, ...rest } = p;
    await api.updateProfile(p.id, { ...rest, is_primary: true });
    await app.refresh();
  };
  const remove = async () => {
    if (!toDelete) return;
    await api.deleteProfile(toDelete.id);
    setToDelete(null);
    await app.refresh();
  };

  return (
    <main className="page" id="main">
      <header className="page-head">
        <h1 className="display-sm">{t('profiles.title')}</h1>
        {!adding && <button className="btn btn-primary" onClick={() => setAdding(true)}>{t('profiles.add')}</button>}
      </header>
      {adding && (
        <Card title={t('profiles.add')} action={app.profiles.length > 0 ? <button className="btn btn-link" onClick={() => setAdding(false)}>{t('common.cancel')}</button> : undefined}>
          <BirthForm onSubmit={create} submitLabel={t('common.save')} busy={busy}
            initial={app.profiles.length === 0 ? { name: '', relation: 'self', birth_date: '', birth_time: '12:00', time_accuracy: 'exact', uncertainty_minutes: 30, place_label: null, latitude: NaN, longitude: NaN, timezone: '' } : undefined} />
          {error && <ErrorNote message={error} />}
        </Card>
      )}
      <ul className="profile-list">
        {app.profiles.map((p) => (
          <li key={p.id} className="card profile">
            <div>
              <h2 className="card-title">{p.name} {p.is_primary && <span className="tag">{t('profiles.primary')}</span>}</h2>
              <p className="hint">{t(`relation.${p.relation}`)} · {fmtDate(p.birth_date + 'T12:00:00')} · {p.birth_time ?? t('chart.time_unknown')} · {p.place_label}</p>
            </div>
            <div className="actions">
              <a className="btn btn-quiet" href={`#/chart/${p.id}`}>{t('nav.chart')}</a>
              {!p.is_primary && <button className="btn btn-link" onClick={() => makePrimary(p)}>{t('profiles.make_primary')}</button>}
              <button className="btn btn-link danger" onClick={() => setToDelete(p)}>{t('common.delete')}</button>
            </div>
          </li>
        ))}
      </ul>
      <Dialog open={!!toDelete} title={t('common.delete')} onClose={() => setToDelete(null)}>
        <p>{toDelete && t('profiles.delete_confirm', { name: toDelete.name })}</p>
        <div className="actions">
          <button className="btn btn-quiet" onClick={() => setToDelete(null)}>{t('common.cancel')}</button>
          <button className="btn btn-danger" onClick={remove}>{t('common.delete')}</button>
        </div>
      </Dialog>
    </main>
  );
}
