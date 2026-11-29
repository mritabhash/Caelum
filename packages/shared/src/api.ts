// Typed API client shared by web and mobile. Uses fetch with cookies.
import type {
  AIInfo, AstroEvent, BirthProfile, BirthProfileInput, Chart, Conversation, Insight, Message, Place,
  Preferences, Sky, StreamEvent, Tradition, User,
} from './types';

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string, public details?: unknown) {
    super(message);
  }
}

let BASE = '';
export function setApiBase(base: string): void { BASE = base; }

async function request<T>(method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const res = await fetch(BASE + path, {
    method,
    credentials: 'include',
    headers: body !== undefined ? { 'Content-Type': 'application/json' } : undefined,
    body: body !== undefined ? JSON.stringify(body) : undefined,
    signal,
  });
  const text = await res.text();
  const data = text ? JSON.parse(text) : {};
  if (!res.ok) {
    const e = (data && data.error) || { code: 'http_error', message: `Request failed (${res.status})` };
    throw new ApiError(res.status, e.code, e.message, e.details);
  }
  return data as T;
}

const qs = (o: Record<string, string | number | undefined>) =>
  Object.entries(o).filter(([, v]) => v !== undefined && v !== '').map(([k, v]) => `${k}=${encodeURIComponent(String(v))}`).join('&');

export const api = {
  me: () => request<{ user: User | null }>('GET', '/api/auth/me'),
  providers: () => request<Record<'email' | 'google' | 'apple' | 'phone', boolean>>('GET', '/api/auth/providers'),
  guest: () => request<{ user: User }>('POST', '/api/auth/guest'),
  register: (b: { email: string; password: string; display_name: string; age_confirmed: boolean }) => request<{ user: User }>('POST', '/api/auth/register', b),
  login: (b: { email: string; password: string }) => request<{ user: User }>('POST', '/api/auth/login', b),
  logout: () => request<{ ok: boolean }>('POST', '/api/auth/logout'),
  updatePreferences: (b: Partial<Preferences>) => request<{ preferences: Preferences }>('PATCH', '/api/me/preferences', b),

  profiles: () => request<{ profiles: BirthProfile[] }>('GET', '/api/profiles'),
  createProfile: (b: BirthProfileInput) => request<{ profile: BirthProfile }>('POST', '/api/profiles', b),
  updateProfile: (id: string, b: BirthProfileInput) => request<{ profile: BirthProfile }>('PUT', `/api/profiles/${id}`, b),
  deleteProfile: (id: string) => request<{ deleted: boolean }>('DELETE', `/api/profiles/${id}`),
  chart: (id: string, o: { system: Tradition; house_system?: string; ayanamsa?: string }) =>
    request<Chart>('GET', `/api/profiles/${id}/chart?${qs(o)}`),
  insight: (id: string, system: Tradition) => request<Insight>('GET', `/api/profiles/${id}/insight?${qs({ system })}`),
  sky: (system: Tradition) => request<Sky>('GET', `/api/sky?${qs({ system })}`),
  events: (system: Tradition, days = 21) => request<{ events: AstroEvent[] }>('GET', `/api/events?${qs({ system, days })}`),
  compatibility: (b: { profile_a: string; profile_b: string; system: Tradition }) => request<Record<string, any>>('POST', '/api/compatibility', b),
  geoSearch: (q: string) => request<{ results: Place[] }>('GET', `/api/geo/search?${qs({ q })}`),
  timezones: () => request<{ timezones: string[] }>('GET', '/api/geo/timezones'),

  aiInfo: () => request<AIInfo>('GET', '/api/ai/info'),
  conversations: () => request<{ conversations: Conversation[] }>('GET', '/api/conversations'),
  createConversation: (b: Partial<Conversation>) => request<{ conversation: Conversation }>('POST', '/api/conversations', b),
  conversation: (id: string) => request<{ conversation: Conversation; messages: Message[] }>('GET', `/api/conversations/${id}`),
  updateConversation: (id: string, b: Partial<Conversation>) => request<{ conversation: Conversation; messages: Message[] }>('PATCH', `/api/conversations/${id}`, b),
  deleteConversation: (id: string) => request<{ deleted: boolean }>('DELETE', `/api/conversations/${id}`),
  cancel: (messageId: string) => request<{ cancelled: boolean }>('POST', `/api/messages/${messageId}/cancel`),
  feedback: (messageId: string, rating: 1 | -1) => request<{ ok: boolean }>('POST', `/api/messages/${messageId}/feedback`, { rating }),

  consents: () => request<{ consents: Record<string, boolean>; policy_version: string }>('GET', '/api/account/consents'),
  setConsents: (b: Record<string, boolean>) => request<{ consents: Record<string, boolean> }>('PUT', '/api/account/consents', b),
  exportUrl: () => `${BASE}/api/account/export`,
  deleteAccount: () => request<{ deleted: boolean }>('DELETE', '/api/account'),
};

/** POST that returns a Server-Sent Events stream; yields parsed events. */
export async function* streamPost(path: string, body: unknown, signal: AbortSignal): AsyncGenerator<StreamEvent> {
  const res = await fetch(BASE + path, {
    method: 'POST', credentials: 'include', signal,
    headers: body !== undefined ? { 'Content-Type': 'application/json' } : undefined,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  if (!res.ok || !res.body) {
    const data = await res.json().catch(() => ({}));
    const e = data.error || { code: 'http_error', message: `Request failed (${res.status})` };
    throw new ApiError(res.status, e.code, e.message, e.details);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = '';
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    let idx: number;
    while ((idx = buf.indexOf('\n\n')) >= 0) {
      const frame = buf.slice(0, idx);
      buf = buf.slice(idx + 2);
      for (const line of frame.split('\n')) {
        if (line.startsWith('data: ')) yield JSON.parse(line.slice(6)) as StreamEvent;
      }
    }
  }
}

export const sendMessage = (conversationId: string, content: string, signal: AbortSignal) =>
  streamPost(`/api/conversations/${conversationId}/messages`, { content }, signal);
export const regenerate = (messageId: string, signal: AbortSignal) =>
  streamPost(`/api/messages/${messageId}/regenerate`, undefined, signal);
