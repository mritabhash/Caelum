// Shared API contract for web and (future) Expo mobile clients.
// Mirrors the JSON returned by services/api and services/engine.

export type Tradition = 'western' | 'vedic';
export type TimeAccuracy = 'exact' | 'approximate' | 'unknown';
export type Relation = 'self' | 'partner' | 'family' | 'friend' | 'other';
export type Personality = 'reflective' | 'analytical' | 'philosophical' | 'compassionate' | 'traditional';
export type SignKey =
  | 'aries' | 'taurus' | 'gemini' | 'cancer' | 'leo' | 'virgo'
  | 'libra' | 'scorpio' | 'sagittarius' | 'capricorn' | 'aquarius' | 'pisces';

export interface Preferences {
  language: string;
  tradition: Tradition;
  personality: Personality;
  house_system: 'placidus' | 'whole_sign' | 'equal';
  ayanamsa: 'lahiri' | 'raman' | 'krishnamurti' | 'fagan_bradley';
  interests: string[];
}

export interface User {
  id: string;
  email: string | null;
  display_name: string | null;
  role: 'user' | 'astrologer' | 'support' | 'admin';
  is_guest: boolean;
  preferences: Preferences;
}

export interface BirthProfileInput {
  name: string;
  relation: Relation;
  birth_date: string;
  birth_time: string | null;
  time_accuracy: TimeAccuracy;
  uncertainty_minutes: number;
  place_label: string | null;
  latitude: number;
  longitude: number;
  timezone: string;
  is_primary?: boolean;
}

export interface BirthProfile extends BirthProfileInput {
  id: string;
  is_primary: boolean;
  created_at: string;
  updated_at: string;
}

export interface Place {
  name: string; admin: string; country: string; latitude: number; longitude: number; timezone: string; label: string;
}

export interface SignBlock {
  longitude: number; sign: SignKey; sign_index: number; sign_name: string; degree_in_sign: number; dms: string;
}

export interface PlanetPos extends SignBlock {
  key: string; speed?: number; retrograde?: boolean; house?: number; latitude?: number;
}

export interface Aspect { a: string; b: string; aspect: string; angle: number; orb: number; applying: boolean | null }

export interface Reliability {
  time_accuracy: TimeAccuracy; uncertainty_minutes: number; unavailable: string[]; warnings: string[];
}

export interface BirthMeta {
  local_time: string; utc_time: string; utc_offset_hours: number; dst: boolean; timezone: string;
  latitude: number; longitude: number; place: string | null; notes: string[];
}

export interface WesternChart {
  system: 'western'; zodiac: 'tropical'; engine_version: string;
  ephemeris: { provider: string; accuracy: string };
  birth: BirthMeta; options: { house_system: string | null; node_type: string };
  reliability: Reliability;
  big_three: { sun: SignKey; moon: SignKey; rising: SignKey | null };
  planets: PlanetPos[];
  angles: { ascendant: SignBlock; midheaven: SignBlock; descendant: SignBlock; imum_coeli: SignBlock } | null;
  houses: { system: string; cusps: (SignBlock & { house: number })[] } | null;
  aspects: Aspect[];
  balance: { elements: Record<string, number>; modalities: Record<string, number> };
}

export interface Nakshatra { index: number; name: string; pada: number; lord: string; fraction_elapsed: number }

export interface Graha extends PlanetPos {
  rashi: string; nakshatra: Nakshatra; navamsa_sign: SignKey; dignity: string | null;
}

export interface ChartCell { sign: SignKey; sign_index: number; occupants: string[]; is_lagna: boolean }

export interface DashaPeriod { lord: string; start: string; end: string; years?: number; antardashas?: DashaPeriod[] }

export interface Panchang {
  moment: string;
  tithi: { number: number; name: string; paksha: string };
  nakshatra: Nakshatra; yoga: { number: number; name: string }; karana: { number: number; name: string };
  vara: { name: string; lord: string }; sunrise: string | null; sunset: string | null; ayanamsa: string;
}

export interface VedicChart {
  system: 'vedic'; zodiac: 'sidereal'; engine_version: string;
  ephemeris: { provider: string; accuracy: string };
  birth: BirthMeta;
  options: { ayanamsa: string; ayanamsa_value: number; house_system: 'whole_sign'; node_type: string };
  reliability: Reliability;
  lagna: (SignBlock & { rashi: string; lord: string; nakshatra: Nakshatra; navamsa_sign: SignKey }) | null;
  moon_sign: { sign: SignKey; rashi: string };
  sun_sign_sidereal: SignKey;
  janma_nakshatra: Nakshatra;
  grahas: Graha[];
  bhavas: { house: number; sign: SignKey; sign_index: number; lord: string; occupants: string[] }[] | null;
  rashi_chart: ChartCell[];
  navamsa_chart: ChartCell[];
  dasha: { system: string; balance_at_birth_years: number; moon_nakshatra: string; mahadashas: DashaPeriod[] };
  current_dasha: { mahadasha: string; mahadasha_end: string; antardasha: string | null; antardasha_end: string | null } | null;
  panchang: Panchang;
  manglik: { is_manglik: boolean; reference: string; mars_house_from: Record<string, number>; mitigating_factors: string[]; note: string };
}

export type Chart = WesternChart | VedicChart;

export interface Insight {
  date: string; text: string; basis: string; disclaimer: string;
  data: { moon_sign: SignKey; phase: string; moon_house?: number | null; retrograde?: string[] };
}

export interface Sky {
  moment: string; system: Tradition; zodiac: string; positions: PlanetPos[];
  moon_phase: { elongation: number; illumination: number; phase: string; moon_sign: SignKey };
}

export interface AstroEvent {
  type: 'lunation' | 'ingress' | 'station'; at: string; sign: SignKey; phase?: string; body?: string;
  direction?: string; retrograde?: boolean;
}

export interface Conversation {
  id: string; profile_id: string | null; title: string; tradition: Tradition; personality: Personality;
  language: string; created_at: string; updated_at: string; message_count?: number;
}

export interface Message {
  id: string; role: 'user' | 'assistant'; content: string;
  status: 'streaming' | 'complete' | 'cancelled' | 'error' | 'superseded';
  created_at: string; provider: string | null; model: string | null; is_mock: boolean;
  prompt_version: string | null; safety_category: string | null; reply_to: string | null; tools_used: string[];
}

export type StreamEvent =
  | { type: 'start'; message_id: string; user_message_id: string }
  | { type: 'meta'; provider: string; model: string; is_mock: boolean; prompt_version: string }
  | { type: 'delta'; text: string }
  | { type: 'tool'; name: string }
  | { type: 'error'; message: string }
  | { type: 'done'; message_id: string; status: Message['status']; is_mock: boolean; provider: string; model: string; tools_used: string[] };

export interface AIInfo {
  provider: string; model: string; is_mock: boolean; streaming: boolean; tool_calling: boolean;
  languages: string[]; personalities: Personality[]; quota: { limit: number; used: number };
  suggestions: string[]; suggestions_by_tradition: Record<string, string[]>;
}

export interface Koota { key: string; max: number; score: number; detail: string }

export interface ApiErrorBody { error: { code: string; message: string; details?: unknown } }
