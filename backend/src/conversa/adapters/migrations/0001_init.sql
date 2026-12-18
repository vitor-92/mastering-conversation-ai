-- Initial schema. Timestamps are ISO-8601 UTC strings; JSON columns hold
-- pydantic-serialised domain objects that are always read and written whole.

CREATE TABLE sessions (
    id          TEXT PRIMARY KEY,
    scenario_id TEXT NOT NULL,
    level       TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    ended_at    TEXT,
    summary     TEXT            -- JSON SessionSummary
);

CREATE TABLE messages (
    id          TEXT PRIMARY KEY,
    session_id  TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    role        TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content     TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
CREATE INDEX idx_messages_session ON messages(session_id, created_at);

CREATE TABLE corrections (
    message_id  TEXT PRIMARY KEY REFERENCES messages(id) ON DELETE CASCADE,
    is_correct  INTEGER NOT NULL,
    payload     TEXT NOT NULL   -- JSON Correction
);

-- One row per issue, so progress queries are plain SQL aggregates.
CREATE TABLE correction_issues (
    message_id  TEXT NOT NULL REFERENCES corrections(message_id) ON DELETE CASCADE,
    category    TEXT NOT NULL
);
CREATE INDEX idx_issues_category ON correction_issues(category);

CREATE TABLE review_cards (
    id            TEXT PRIMARY KEY,
    message_id    TEXT NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    due_at        TEXT NOT NULL,
    payload       TEXT NOT NULL -- JSON ReviewCard
);
CREATE INDEX idx_cards_due ON review_cards(due_at);
