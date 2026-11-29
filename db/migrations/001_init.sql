-- Caelum initial schema.
-- Portable SQL: runs on SQLite (development) and PostgreSQL (production).
-- Identifiers are text UUIDs, timestamps ISO-8601 UTC text, booleans integers.

CREATE TABLE users (
    id                  TEXT PRIMARY KEY,
    email               TEXT UNIQUE,
    password_hash       TEXT,
    display_name        TEXT,
    role                TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'astrologer', 'support', 'admin')),
    is_guest            INTEGER NOT NULL DEFAULT 0,
    birth_year_attested INTEGER,
    created_at          TEXT NOT NULL,
    last_seen_at        TEXT
);

CREATE TABLE auth_identities (
    id               TEXT PRIMARY KEY,
    user_id          TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    provider         TEXT NOT NULL,            -- google | apple | phone
    provider_subject TEXT NOT NULL,
    created_at       TEXT NOT NULL,
    UNIQUE (provider, provider_subject)
);

CREATE TABLE sessions (
    id          TEXT PRIMARY KEY,
    user_id     TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash  TEXT NOT NULL UNIQUE,
    created_at  TEXT NOT NULL,
    expires_at  TEXT NOT NULL,
    user_agent  TEXT
);
CREATE INDEX idx_sessions_user ON sessions(user_id);

CREATE TABLE phone_otps (
    id          TEXT PRIMARY KEY,
    phone_hash  TEXT NOT NULL,
    code_hash   TEXT NOT NULL,
    attempts    INTEGER NOT NULL DEFAULT 0,
    expires_at  TEXT NOT NULL,
    created_at  TEXT NOT NULL
);

CREATE TABLE user_preferences (
    user_id      TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    language     TEXT NOT NULL DEFAULT 'en',
    tradition    TEXT NOT NULL DEFAULT 'western' CHECK (tradition IN ('western', 'vedic')),
    personality  TEXT NOT NULL DEFAULT 'reflective',
    house_system TEXT NOT NULL DEFAULT 'placidus',
    ayanamsa     TEXT NOT NULL DEFAULT 'lahiri',
    interests    TEXT NOT NULL DEFAULT '[]',
    updated_at   TEXT NOT NULL
);

CREATE TABLE birth_profiles (
    id                  TEXT PRIMARY KEY,
    user_id             TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name                TEXT NOT NULL,
    relation            TEXT NOT NULL DEFAULT 'self' CHECK (relation IN ('self', 'partner', 'family', 'friend', 'other')),
    birth_date          TEXT NOT NULL,
    birth_time          TEXT,
    time_accuracy       TEXT NOT NULL DEFAULT 'exact' CHECK (time_accuracy IN ('exact', 'approximate', 'unknown')),
    uncertainty_minutes INTEGER NOT NULL DEFAULT 0,
    place_label         TEXT,
    latitude            REAL NOT NULL,
    longitude           REAL NOT NULL,
    timezone            TEXT NOT NULL,
    is_primary          INTEGER NOT NULL DEFAULT 0,
    created_at          TEXT NOT NULL,
    updated_at          TEXT NOT NULL
);
CREATE INDEX idx_profiles_user ON birth_profiles(user_id);

-- Append-only consent log (latest row per type wins)
CREATE TABLE consents (
    id             TEXT PRIMARY KEY,
    user_id        TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    consent_type   TEXT NOT NULL,          -- training_data | marketing | terms
    granted        INTEGER NOT NULL,
    policy_version TEXT NOT NULL,
    created_at     TEXT NOT NULL
);
CREATE INDEX idx_consents_user ON consents(user_id, consent_type);

CREATE TABLE conversations (
    id          TEXT PRIMARY KEY,
    user_id     TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    profile_id  TEXT REFERENCES birth_profiles(id) ON DELETE SET NULL,
    title       TEXT NOT NULL DEFAULT 'New conversation',
    tradition   TEXT NOT NULL DEFAULT 'western',
    personality TEXT NOT NULL DEFAULT 'reflective',
    language    TEXT NOT NULL DEFAULT 'en',
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE INDEX idx_conversations_user ON conversations(user_id, updated_at);

CREATE TABLE messages (
    id              TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role            TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content         TEXT NOT NULL DEFAULT '',
    status          TEXT NOT NULL DEFAULT 'complete' CHECK (status IN ('streaming', 'complete', 'cancelled', 'error', 'superseded')),
    reply_to        TEXT,
    provider        TEXT,
    model           TEXT,
    is_mock         INTEGER NOT NULL DEFAULT 0,
    prompt_version  TEXT,
    usage           TEXT,
    tools_used      TEXT,
    safety_category TEXT,
    created_at      TEXT NOT NULL
);
CREATE INDEX idx_messages_conversation ON messages(conversation_id, created_at);

CREATE TABLE message_feedback (
    id         TEXT PRIMARY KEY,
    message_id TEXT NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    user_id    TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    rating     INTEGER NOT NULL CHECK (rating IN (-1, 1)),
    comment    TEXT,
    created_at TEXT NOT NULL,
    UNIQUE (message_id, user_id)
);

CREATE TABLE app_settings (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    updated_by TEXT
);

CREATE TABLE audit_log (
    id            TEXT PRIMARY KEY,
    actor_user_id TEXT,
    action        TEXT NOT NULL,
    target        TEXT,
    details       TEXT,
    ip            TEXT,
    created_at    TEXT NOT NULL
);
CREATE INDEX idx_audit_created ON audit_log(created_at);

CREATE TABLE knowledge_documents (
    id         TEXT PRIMARY KEY,
    title      TEXT NOT NULL,
    tradition  TEXT NOT NULL,
    language   TEXT NOT NULL,
    author     TEXT,
    edition    TEXT,
    license    TEXT NOT NULL,
    category   TEXT NOT NULL,
    source_url TEXT,
    approved   INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE knowledge_chunks (
    id          TEXT PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES knowledge_documents(id) ON DELETE CASCADE,
    ordinal     INTEGER NOT NULL,
    text        TEXT NOT NULL,
    embedding   BLOB              -- PostgreSQL: vector(N) via pgvector
);
