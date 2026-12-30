-- Ways to study: how a set began, the guided steps on a lesson's cards, memory of study cards, and every quick try.
ALTER TABLE sets ADD COLUMN way TEXT;                                       -- lesson | tutor | build | topic. Null: a plain set
ALTER TABLE cards ADD COLUMN guide TEXT;                                    -- worked | last | all. Null: on their own
CREATE TABLE study_cards (                                                  -- a card from study.json (docs/STUDY.md) once it has been graded
    card_id TEXT PRIMARY KEY, exam_id TEXT NOT NULL, stage INTEGER NOT NULL DEFAULT 1, fsrs_json TEXT NOT NULL, due_at TEXT NOT NULL, last_at TEXT NOT NULL
);
CREATE TABLE study_tries (                                                  -- append only. card: graded by hand. spot, step: checked by the app
    id INTEGER PRIMARY KEY AUTOINCREMENT, exam_id TEXT NOT NULL, kind TEXT NOT NULL CHECK (kind IN ('card','spot','step')), item TEXT NOT NULL, scope TEXT NOT NULL,
    round TEXT, given TEXT, correct INTEGER, ms INTEGER, at TEXT NOT NULL, request TEXT UNIQUE
);
CREATE INDEX study_tries_item ON study_tries(exam_id, kind, item, at);
CREATE INDEX study_tries_at ON study_tries(exam_id, at);
