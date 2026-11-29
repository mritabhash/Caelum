import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { LANGUAGES, useI18n, I18nProvider } from './i18n';
import { Auth } from './pages/Auth';
import { ChartPage } from './pages/ChartPage';
import { Chat } from './pages/Chat';
import { Compatibility } from './pages/Compatibility';
import { Home } from './pages/Home';
import { Profiles } from './pages/Profiles';
import { Settings } from './pages/Settings';
import { Onboarding, Welcome } from './pages/Welcome';
import { Spinner } from './components/ui';
import { AppProvider, go, useApp, useRoute } from './state';
import './styles.css';

const NAV = [
  { path: '/home', key: 'nav.today', icon: '☉' },
  { path: '/chart', key: 'nav.chart', icon: '◎' },
  { path: '/chat', key: 'nav.astrologer', icon: '✶' },
  { path: '/compatibility', key: 'nav.compatibility', icon: '⚭' },
  { path: '/profiles', key: 'nav.profiles', icon: '❋' },
];

function Shell() {
  const { t } = useI18n();
  const app = useApp();
  const { path, parts } = useRoute();

  if (!app.ready) return <div className="boot"><Spinner /></div>;

  const publicRoutes = ['/', '/onboarding', '/auth', '/auth/signup'];
  if (!app.user && !publicRoutes.includes(path)) { go('/'); return null; }
  if (app.user && path === '/') { go(app.profiles.length ? '/home' : '/onboarding'); return null; }

  const section = parts[0] ?? '';
  let page;
  switch (section) {
    case '': page = <Welcome />; break;
    case 'onboarding': page = <Onboarding />; break;
    case 'auth': page = <Auth mode={parts[1] === 'signup' ? 'signup' : undefined} />; break;
    case 'home': page = <Home />; break;
    case 'chart': page = <ChartPage profileId={parts[1]} />; break;
    case 'chat': page = <Chat conversationId={parts[1]} />; break;
    case 'compatibility': page = <Compatibility />; break;
    case 'profiles': page = <Profiles />; break;
    case 'settings': page = <Settings />; break;
    default: page = <Home />;
  }
  const chrome = !!app.user && !['', 'onboarding', 'auth'].includes(section);

  return (
    <>
      <a className="skip" href="#main" onClick={(e: { preventDefault(): void }) => {
        e.preventDefault();
        const m = document.getElementById('main');
        if (m) { m.setAttribute('tabindex', '-1'); m.focus(); }
      }}>Skip to content</a>
      {chrome && (
        <header className="topbar">
          <a className="wordmark" href="#/home" aria-label={t('app.name')}>
            <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><circle cx="12" cy="12" r="9.5" /><path d="M12 2.5 L13.4 10.6 L21.5 12 L13.4 13.4 L12 21.5 L10.6 13.4 L2.5 12 L10.6 10.6 Z" /></svg>
            <span>{t('app.name')}</span>
          </a>
          <nav className="nav" aria-label="Primary">
            {NAV.map((n) => (
              <a key={n.path} href={`#${n.path}`} aria-current={`/${section}` === n.path ? 'page' : undefined}>
                <span className="nav-icon" aria-hidden="true">{n.icon}</span><span className="nav-label">{t(n.key)}</span>
              </a>
            ))}
          </nav>
          <a className="settings-link" href="#/settings" aria-current={section === 'settings' ? 'page' : undefined} aria-label={t('nav.settings')}>
            <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true"><circle cx="12" cy="12" r="3.2" /><circle cx="12" cy="12" r="8.5" strokeDasharray="2.2 2.2" /></svg>
          </a>
        </header>
      )}
      <header className="atlas-bar"><a href="#/" className="atlas-word">✧ Caelum</a><a href="https://quiet-arcade.club/">Quiet Arcade ↗</a></header>
      {page}
    </>
  );
}

function initialLanguage(saved?: string): string {
  if (saved) return saved;
  const browser = navigator.language.split('-')[0];
  return LANGUAGES.some((l) => l.code === browser) ? browser : 'en';
}

function Root() {
  const app = useApp();
  if (!app.ready) return <div className="boot"><Spinner /></div>;
  return (
    <I18nProvider initial={initialLanguage(app.user?.preferences.language)}>
      <Shell />
    </I18nProvider>
  );
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <AppProvider><Root /></AppProvider>
  </StrictMode>,
);
