import { useEffect, useRef, useState } from 'react';
import { ApiError, api, regenerate as regenerateStream, sendMessage } from '../../../../packages/shared/src/api';
import type { AIInfo, Conversation, Message, Personality, StreamEvent, Tradition } from '../../../../packages/shared/src/types';
import { PaintedAstrologer } from '../components/PaintedAstrologer';
import { Markdown } from '../components/Markdown';
import { Dialog, ErrorNote, Spinner } from '../components/ui';
import { useI18n } from '../i18n';
import { go, useApp } from '../state';

const PERSONALITIES: Personality[] = ['reflective', 'analytical', 'philosophical', 'compassionate', 'traditional'];

export function Chat({ conversationId }: { conversationId?: string }) {
  const { t } = useI18n();
  const app = useApp();
  const [info, setInfo] = useState<AIInfo | null>(null);
  const [threads, setThreads] = useState<Conversation[]>([]);
  const [convo, setConvo] = useState<Conversation | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState('');
  const [streaming, setStreaming] = useState<{ id: string | null; tool: string | null } | null>(null);
  const [error, setError] = useState('');
  const [drawer, setDrawer] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [rated, setRated] = useState<Record<string, number>>({});
  const abortRef = useRef<AbortController | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLTextAreaElement | null>(null);

  const loadThreads = () => api.conversations().then((r) => setThreads(r.conversations));
  const loadInfo = () => api.aiInfo().then(setInfo).catch(() => undefined);

  useEffect(() => { loadThreads(); loadInfo(); }, []);
  useEffect(() => {
    abortRef.current?.abort();
    setStreaming(null); setError('');
    if (!conversationId) { setConvo(null); setMessages([]); return; }
    api.conversation(conversationId).then((r) => { setConvo(r.conversation); setMessages(r.messages); })
      .catch(() => go('/chat'));
  }, [conversationId]);
  useEffect(() => { endRef.current?.scrollIntoView({ block: 'end', behavior: 'smooth' }); }, [messages]);

  const ensureConvo = async (): Promise<Conversation> => {
    if (convo) return convo;
    const { conversation } = await api.createConversation({ tradition: app.tradition });
    setConvo(conversation);
    window.history.replaceState(null, '', `#/chat/${conversation.id}`);
    return conversation;
  };

  const consume = async (iter: AsyncGenerator<StreamEvent>, placeholderId: string) => {
    let realId = placeholderId;
    for await (const ev of iter) {
      if (ev.type === 'start') {
        realId = ev.message_id;
        const uid = ev.user_message_id;
        setMessages((ms) => ms.map((m) => m.id === placeholderId ? { ...m, id: realId, reply_to: uid }
          : m.id === 'pending-user' ? { ...m, id: uid } : m));
        setStreaming({ id: realId, tool: null });
      } else if (ev.type === 'meta') {
        setMessages((ms) => ms.map((m) => m.id === realId ? { ...m, is_mock: ev.is_mock, model: ev.model, provider: ev.provider } : m));
      } else if (ev.type === 'delta') {
        setStreaming((s) => s && { ...s, tool: null });
        setMessages((ms) => ms.map((m) => m.id === realId ? { ...m, content: m.content + ev.text } : m));
      } else if (ev.type === 'tool') {
        setStreaming((s) => s && { ...s, tool: ev.name });
      } else if (ev.type === 'error') {
        setError(ev.message);
      } else if (ev.type === 'done') {
        setMessages((ms) => ms.map((m) => m.id === realId ? { ...m, status: ev.status, tools_used: ev.tools_used } : m));
      }
    }
  };

  const run = async (makeIter: (signal: AbortSignal) => AsyncGenerator<StreamEvent>, placeholderId: string) => {
    const ctrl = new AbortController();
    abortRef.current = ctrl;
    setStreaming({ id: null, tool: null });
    try {
      await consume(makeIter(ctrl.signal), placeholderId);
    } catch (e) {
      if ((e as Error).name === 'AbortError') {
        setMessages((ms) => ms.map((m) => m.status === 'streaming' ? { ...m, status: 'cancelled' } : m));
      } else {
        setError(e instanceof ApiError ? e.message : t('common.error'));
        setMessages((ms) => ms.filter((m) => m.id !== placeholderId && !(m.id === 'pending-user' && e instanceof ApiError && e.status === 429)));
      }
    } finally {
      setStreaming(null);
      abortRef.current = null;
      loadThreads(); loadInfo();
    }
  };

  const blank = (id: string, role: Message['role'], content = ''): Message => ({
    id, role, content, status: role === 'assistant' ? 'streaming' : 'complete', created_at: new Date().toISOString(),
    provider: null, model: null, is_mock: false, prompt_version: null, safety_category: null, reply_to: null, tools_used: [],
  });

  const send = async (text: string) => {
    const content = text.trim();
    if (!content || streaming) return;
    setError(''); setDraft('');
    const c = await ensureConvo();
    setMessages((ms) => [...ms, blank('pending-user', 'user', content), blank('pending-assistant', 'assistant')]);
    await run((signal) => sendMessage(c.id, content, signal), 'pending-assistant');
    api.conversation(c.id).then((r) => setConvo(r.conversation)).catch(() => undefined);
    inputRef.current?.focus();
  };

  const stop = async () => {
    if (streaming?.id) await api.cancel(streaming.id).catch(() => undefined);
    abortRef.current?.abort();
  };

  const doRegenerate = async (m: Message) => {
    if (streaming) return;
    setError('');
    setMessages((ms) => ms.map((x) => x.id === m.id ? blank('pending-assistant', 'assistant') : x));
    await run((signal) => regenerateStream(m.id, signal), 'pending-assistant');
  };

  const rate = async (m: Message, r: 1 | -1) => {
    await api.feedback(m.id, r);
    setRated((o) => ({ ...o, [m.id]: r }));
  };

  const updateConvo = async (patch: Partial<Conversation>) => {
    if (!convo) return;
    const r = await api.updateConversation(convo.id, patch);
    setConvo(r.conversation);
    loadThreads();
  };

  const removeConvo = async () => {
    if (!convo) return;
    await api.deleteConversation(convo.id);
    setConfirmDelete(false);
    loadThreads();
    go('/chat');
  };

  const tradition: Tradition = convo?.tradition ?? app.tradition;
  const suggestions = info?.suggestions_by_tradition[app.profiles.length ? tradition : 'none'] ?? [];
  const lastAssistant = [...messages].reverse().find((m) => m.role === 'assistant');

  return (
    <main className="page chat" id="main">
      <aside className={`threads ${drawer ? 'open' : ''}`} aria-label={t('chat.threads')}>
        <button className="btn btn-primary wide" onClick={() => { setDrawer(false); go('/chat'); }}>{t('chat.new')}</button>
        <ul>
          {threads.map((th) => (
            <li key={th.id}>
              <a href={`#/chat/${th.id}`} aria-current={th.id === convo?.id ? 'page' : undefined} onClick={() => setDrawer(false)}>
                <span>{th.title}</span><small>{t(`common.${th.tradition}`)}</small>
              </a>
            </li>
          ))}
        </ul>
      </aside>

      <section className="chat-main">
        <header className="chat-head">
          <button className="btn btn-quiet threads-toggle" aria-expanded={drawer} onClick={() => setDrawer(!drawer)}>☰ <span className="sr-only">{t('chat.threads')}</span></button>
          <h1 className="title">{convo?.title ?? t('chat.title')}</h1>
          {info?.is_mock && <span className="badge" title={t('chat.mock_note')}>{t('chat.mock_badge')}</span>}
          <div className="chat-controls">
            <label className="inline-select">{t('chat.tradition')}
              <select value={tradition} disabled={!!streaming}
                onChange={(e: { target: HTMLSelectElement }) => convo ? updateConvo({ tradition: e.target.value as Tradition }) : app.setTradition(e.target.value as Tradition)}>
                <option value="western">{t('common.western')}</option><option value="vedic">{t('common.vedic')}</option>
              </select>
            </label>
            <label className="inline-select">{t('chat.personality')}
              <select value={convo?.personality ?? app.user?.preferences.personality ?? 'reflective'} disabled={!convo || !!streaming}
                onChange={(e: { target: HTMLSelectElement }) => updateConvo({ personality: e.target.value as Personality })}>
                {PERSONALITIES.map((p) => <option key={p} value={p}>{t(`personality.${p}`)}</option>)}
              </select>
            </label>
            {app.profiles.length > 1 && convo && (
              <label className="inline-select">{t('chat.profile')}
                <select value={convo.profile_id ?? ''} disabled={!!streaming} onChange={(e: { target: HTMLSelectElement }) => updateConvo({ profile_id: e.target.value })}>
                  {app.profiles.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                </select>
              </label>
            )}
            {convo && <button className="btn btn-quiet" onClick={() => setConfirmDelete(true)}>{t('common.delete')}</button>}
          </div>
        </header>

        {messages.length > 0 && <div className="chat-portrait-compact"><PaintedAstrologer thinking={!!streaming} /></div>}
        <div className="messages" aria-live="polite" aria-busy={!!streaming}>
          {messages.length === 0 && (
            <div className="chat-empty">
              <PaintedAstrologer thinking={!!streaming} />
              <p className="lede">{t('chat.empty')}</p>
              {info?.is_mock && <p className="hint">{t('chat.mock_note')}</p>}
              <div className="chips">
                {suggestions.map((s) => <button key={s} className="chip" onClick={() => send(s)}>{s}</button>)}
              </div>
            </div>
          )}
          {messages.map((m) => (
            <article key={m.id} className={`msg ${m.role}`}>
              {m.role === 'assistant' ? (
                <>
                  {m.content ? <Markdown source={m.content} /> : streaming?.tool ? <p className="hint">{t('chat.tool', { tool: streaming.tool.replace(/_/g, ' ') })}</p> : <Spinner label="" />}
                  <footer className="msg-meta">
                    {m.is_mock && <span className="badge small">{t('chat.mock_badge')}</span>}
                    {m.status === 'cancelled' && <span className="hint">{t('chat.cancelled')}</span>}
                    {m.status === 'error' && <span className="hint">{t('chat.error')}</span>}
                    {m.status !== 'streaming' && !m.id.startsWith('pending') && m.safety_category !== 'crisis' && (
                      <span className="msg-actions">
                        <button className="icon-btn" aria-label={t('chat.helpful')} aria-pressed={rated[m.id] === 1} onClick={() => rate(m, 1)}>▲</button>
                        <button className="icon-btn" aria-label={t('chat.not_helpful')} aria-pressed={rated[m.id] === -1} onClick={() => rate(m, -1)}>▼</button>
                        {m === lastAssistant && !streaming && <button className="btn btn-link" onClick={() => doRegenerate(m)}>{t('chat.regenerate')}</button>}
                      </span>
                    )}
                  </footer>
                </>
              ) : <p>{m.content}</p>}
            </article>
          ))}
          <div ref={endRef} />
        </div>

        {error && <ErrorNote message={error} />}
        <form className="composer" onSubmit={(e: { preventDefault(): void }) => { e.preventDefault(); send(draft); }}>
          <label htmlFor="composer" className="sr-only">{t('chat.placeholder')}</label>
          <textarea id="composer" ref={inputRef} rows={1} maxLength={4000} placeholder={t('chat.placeholder')} value={draft}
            onChange={(e: { target: HTMLTextAreaElement }) => setDraft(e.target.value)}
            onKeyDown={(e: { key: string; shiftKey: boolean; nativeEvent: { isComposing: boolean }; preventDefault(): void }) => {
              if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(draft); }
            }} />
          {streaming
            ? <button type="button" className="btn btn-quiet" onClick={stop}>{t('chat.stop')}</button>
            : <button className="btn btn-primary" disabled={!draft.trim()}>{t('chat.send')}</button>}
        </form>
        <p className="hint chat-foot">
          {info && t('chat.quota', { used: info.quota.used, limit: info.quota.limit })} · {t('chat.disclaimer')}
        </p>
      </section>

      <Dialog open={confirmDelete} title={t('common.delete')} onClose={() => setConfirmDelete(false)}>
        <p>{t('chat.delete_confirm')}</p>
        <div className="actions">
          <button className="btn btn-quiet" onClick={() => setConfirmDelete(false)}>{t('common.cancel')}</button>
          <button className="btn btn-danger" onClick={removeConvo}>{t('common.delete')}</button>
        </div>
      </Dialog>
    </main>
  );
}
