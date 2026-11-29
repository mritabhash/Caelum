import { useEffect, useState } from 'react';
import { api } from '../../../../packages/shared/src/api';
import type { Preferences } from '../../../../packages/shared/src/types';
import { Card, Dialog, Field } from '../components/ui';
import { LANGUAGES, useI18n } from '../i18n';
import { go, useApp } from '../state';

export function Settings() {
  const { t, setLang } = useI18n();
  const app = useApp();
  const user = app.user!;
  const [prefs, setPrefs] = useState<Preferences>(user.preferences);
  const [saved, setSaved] = useState(false);
  const [consent, setConsent] = useState<boolean | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [confirmText, setConfirmText] = useState('');

  useEffect(() => { api.consents().then((r) => setConsent(r.consents.training_data)).catch(() => setConsent(false)); }, []);

  const save = async (patch: Partial<Preferences>) => {
    const next = { ...prefs, ...patch };
    setPrefs(next);
    await api.updatePreferences(patch);
    if (patch.language) setLang(patch.language);
    if (patch.tradition) app.setTradition(patch.tradition);
    setSaved(true);
    setTimeout(() => setSaved(false), 1600);
    app.refresh();
  };

  const signOut = async () => { await api.logout(); await app.refresh(); go('/'); };
  const deleteAccount = async () => { await api.deleteAccount(); await app.refresh(); go('/'); };

  return (
    <main className="page settings" id="main">
      <header className="page-head"><h1 className="display-sm">{t('settings.title')}</h1>{saved && <span className="badge" role="status">{t('settings.saved')}</span>}</header>
      <Card title={t('settings.account')}>
        {user.is_guest ? (
          <>
            <p>{t('settings.guest')} {t('auth.guest_upgrade')}</p>
            <a className="btn btn-primary" href="#/auth/signup">{t('auth.signup')}</a>
          </>
        ) : (
          <>
            <p>{t('settings.signed_in_as', { email: user.email ?? user.display_name ?? '' })}</p>
            <button className="btn btn-quiet" onClick={signOut}>{t('auth.signout')}</button>
          </>
        )}
      </Card>
      <Card title={t('settings.astrology')}>
        <div className="grid-2">
          <Field id="s-lang" label={t('settings.language')}>
            <select id="s-lang" value={prefs.language} onChange={(e: { target: HTMLSelectElement }) => save({ language: e.target.value })}>
              {LANGUAGES.map((l) => <option key={l.code} value={l.code}>{l.label}</option>)}
            </select>
          </Field>
          <Field id="s-trad" label={t('chat.tradition')}>
            <select id="s-trad" value={prefs.tradition} onChange={(e: { target: HTMLSelectElement }) => save({ tradition: e.target.value as Preferences['tradition'] })}>
              <option value="western">{t('common.western')}</option><option value="vedic">{t('common.vedic')}</option>
            </select>
          </Field>
          <Field id="s-house" label={t('chart.house_system')}>
            <select id="s-house" value={prefs.house_system} onChange={(e: { target: HTMLSelectElement }) => save({ house_system: e.target.value as Preferences['house_system'] })}>
              {['placidus', 'whole_sign', 'equal'].map((h) => <option key={h} value={h}>{t(`house.${h}`)}</option>)}
            </select>
          </Field>
          <Field id="s-ay" label={t('chart.ayanamsa')}>
            <select id="s-ay" value={prefs.ayanamsa} onChange={(e: { target: HTMLSelectElement }) => save({ ayanamsa: e.target.value as Preferences['ayanamsa'] })}>
              {['lahiri', 'raman', 'krishnamurti', 'fagan_bradley'].map((a) => <option key={a} value={a}>{t(`ayanamsa.${a}`)}</option>)}
            </select>
          </Field>
          <Field id="s-voice" label={t('chat.personality')}>
            <select id="s-voice" value={prefs.personality} onChange={(e: { target: HTMLSelectElement }) => save({ personality: e.target.value as Preferences['personality'] })}>
              {['reflective', 'analytical', 'philosophical', 'compassionate', 'traditional'].map((p) => <option key={p} value={p}>{t(`personality.${p}`)}</option>)}
            </select>
          </Field>
        </div>
      </Card>
      <Card title={t('settings.privacy')}>
        <label className="check">
          <input type="checkbox" checked={!!consent} disabled={consent === null}
            onChange={async (e: { target: HTMLInputElement }) => { const v = e.target.checked; setConsent(v); await api.setConsents({ training_data: v }); }} />
          {t('settings.training')}
        </label>
        <p className="hint">{t('settings.training_note')}</p>
        <div className="actions">
          <a className="btn btn-quiet" href={api.exportUrl()} download="caelum-data-export.json">{t('settings.export')}</a>
          <button className="btn btn-link danger" onClick={() => setDeleting(true)}>{t('settings.delete')}</button>
        </div>
      </Card>
      <Dialog open={deleting} title={t('settings.delete')} onClose={() => setDeleting(false)}>
        <p>{t('settings.delete_confirm')}</p>
        <input aria-label="DELETE" value={confirmText} onChange={(e: { target: HTMLInputElement }) => setConfirmText(e.target.value)} />
        <div className="actions">
          <button className="btn btn-quiet" onClick={() => setDeleting(false)}>{t('common.cancel')}</button>
          <button className="btn btn-danger" disabled={confirmText !== 'DELETE'} onClick={deleteAccount}>{t('common.delete')}</button>
        </div>
      </Dialog>
    </main>
  );
}
