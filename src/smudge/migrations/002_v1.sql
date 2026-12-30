-- Version 1.0. Times are ISO UTC text. *_json columns hold the shapes in docs/API.md and docs/ITEMS.md.
ALTER TABLE profile ADD COLUMN stage TEXT;            -- starting | own | site
ALTER TABLE profile ADD COLUMN site TEXT;             -- the prep site they named, free text
ALTER TABLE profile ADD COLUMN onboarded_at TEXT;

ALTER TABLE questions RENAME TO old_questions;
ALTER TABLE attempts  RENAME TO old_attempts;
ALTER TABLE diagnoses RENAME TO old_diagnoses;
ALTER TABLE notes     RENAME TO old_notes;
ALTER TABLE imports   RENAME TO old_imports;

CREATE TABLE settings (key TEXT PRIMARY KEY, value_json TEXT NOT NULL);

-- ---- the bank ----
-- one row per idea. t:<template> (same problem, new numbers), h:<hash> (same text), i:<question id> (too little text to tell)
CREATE TABLE families (
    id TEXT PRIMARY KEY, exam_id TEXT NOT NULL, kind TEXT NOT NULL CHECK (kind IN ('template','content','item')),
    first_met_at TEXT, last_met_at TEXT                                     -- cache of exposures, never the source of truth
);
CREATE TABLE passages (
    id TEXT PRIMARY KEY, exam_id TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'prose', title TEXT, body TEXT NOT NULL,
    parts_json TEXT NOT NULL DEFAULT '[]', figure_json TEXT, source_json TEXT NOT NULL DEFAULT '{}', hash TEXT NOT NULL
);
CREATE TABLE questions (
    id TEXT PRIMARY KEY, exam_id TEXT NOT NULL, section TEXT NOT NULL, type TEXT NOT NULL, subtype TEXT,
    skills_json TEXT NOT NULL DEFAULT '[]', difficulty INTEGER NOT NULL DEFAULT 2, difficulty_basis TEXT NOT NULL DEFAULT 'guess',
    response_json TEXT NOT NULL DEFAULT '{"kind":"one"}', directions TEXT, stem TEXT, passage_id TEXT REFERENCES passages(id), focus TEXT,
    figure_json TEXT, choices_json TEXT NOT NULL DEFAULT '[]', key_json TEXT, explanation_json TEXT NOT NULL DEFAULT '{}',
    origin TEXT NOT NULL CHECK (origin IN ('original','official','generated','logged')), source_json TEXT NOT NULL DEFAULT '{}',
    key_origin_json TEXT NOT NULL DEFAULT '{}', family TEXT NOT NULL REFERENCES families(id), variant TEXT, hash TEXT NOT NULL,
    pack TEXT, test_id TEXT, p_takers REAL, multi_part INTEGER NOT NULL DEFAULT 0,
    playable INTEGER NOT NULL DEFAULT 0,                                    -- has text and a key: may be dealt
    retired_at TEXT, created_at TEXT NOT NULL
);
CREATE INDEX questions_scope ON questions(exam_id, type, subtype) WHERE playable = 1 AND retired_at IS NULL;
CREATE INDEX questions_family ON questions(family);
CREATE INDEX questions_passage ON questions(passage_id);
CREATE TABLE packs (id TEXT PRIMARY KEY, exam_id TEXT NOT NULL, hash TEXT NOT NULL, items INTEGER NOT NULL, loaded_at TEXT NOT NULL);
-- whole tests and sections: official ones fetched to this computer, or our own
CREATE TABLE tests (
    id TEXT PRIMARY KEY, exam_id TEXT NOT NULL, name TEXT NOT NULL, source_id TEXT, sections_json TEXT NOT NULL, -- [{id,section,name,minutes,question_ids}]
    scale_json TEXT, reserve INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL    -- reserve: its questions stay out of drills
);
CREATE TABLE sources (
    id TEXT PRIMARY KEY, exam_id TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'none', path TEXT, detail_json TEXT NOT NULL DEFAULT '{}',
    error TEXT, fetched_at TEXT
);

-- ---- what happened ----
-- append only. shown: the card was on screen. answered. external: done on another site. revealed: saw the key without answering
CREATE TABLE exposures (
    id INTEGER PRIMARY KEY AUTOINCREMENT, family TEXT NOT NULL, question_id TEXT, passage_id TEXT, set_id TEXT, at TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('shown','answered','external','revealed')), correct INTEGER
);
CREATE INDEX exposures_family ON exposures(family, at);
CREATE INDEX exposures_question ON exposures(question_id);
CREATE TABLE sets (
    id TEXT PRIMARY KEY, exam_id TEXT NOT NULL, title TEXT NOT NULL, scope TEXT,
    intent TEXT NOT NULL CHECK (intent IN ('new','redo','again','variant','first','pick','test')),
    timed INTEGER NOT NULL DEFAULT 0, asked INTEGER NOT NULL, request TEXT UNIQUE, by TEXT NOT NULL DEFAULT 'page',
    opened_at TEXT NOT NULL, closed_at TEXT
);
CREATE INDEX sets_open ON sets(exam_id, opened_at) WHERE closed_at IS NULL;
CREATE TABLE cards (
    set_id TEXT NOT NULL REFERENCES sets(id) ON DELETE CASCADE, pos INTEGER NOT NULL, question_id TEXT NOT NULL REFERENCES questions(id),
    family TEXT NOT NULL, met_json TEXT, passage_met INTEGER NOT NULL DEFAULT 0, shown_at TEXT, answer_id TEXT, blind_answer_id TEXT,
    draft_json TEXT, flagged INTEGER NOT NULL DEFAULT 0, struck_json TEXT NOT NULL DEFAULT '[]', marks_json TEXT NOT NULL DEFAULT '[]',
    seconds INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (set_id, pos), UNIQUE (set_id, question_id)
);
CREATE TABLE sections (                                                     -- a timed set. The server owns the clock
    id TEXT PRIMARY KEY, set_id TEXT NOT NULL UNIQUE REFERENCES sets(id) ON DELETE CASCADE, section TEXT NOT NULL, name TEXT NOT NULL,
    test_id TEXT, test_section TEXT, seconds INTEGER NOT NULL, state TEXT NOT NULL DEFAULT 'ready' CHECK (state IN ('ready','running','blind','done')),
    started_at TEXT, deadline_at TEXT, ended_at TEXT, done_at TEXT
);
CREATE TABLE answers (
    id TEXT PRIMARY KEY, question_id TEXT NOT NULL REFERENCES questions(id), family TEXT NOT NULL, exam_id TEXT NOT NULL, set_id TEXT,
    session_id TEXT NOT NULL, answered_at TEXT NOT NULL, given_json TEXT, correct INTEGER, parts_json TEXT NOT NULL DEFAULT '{}', seconds INTEGER,
    clock TEXT NOT NULL CHECK (clock IN ('section','untimed')), mode TEXT NOT NULL CHECK (mode IN ('drill','section','full_test','replay','blind')),
    first_sight INTEGER NOT NULL DEFAULT 1, aided INTEGER NOT NULL DEFAULT 0, confidence TEXT, struck_json TEXT NOT NULL DEFAULT '[]',
    source TEXT NOT NULL, import_id TEXT, request TEXT UNIQUE, section_position INTEGER, platform_test_id TEXT,
    session_started_at TEXT, session_ended_at TEXT
);
CREATE INDEX answers_question ON answers(question_id, answered_at);
CREATE INDEX answers_family ON answers(family, answered_at);
CREATE INDEX answers_time ON answers(exam_id, answered_at);
CREATE TABLE reviews (                                                      -- why an answer was wrong. cause 'unsure' = cannot tell
    answer_id TEXT PRIMARY KEY REFERENCES answers(id) ON DELETE CASCADE, cause TEXT, secondary_cause TEXT, stage TEXT, severity TEXT, evidence TEXT,
    fix TEXT, why_correct TEXT, why_given_wrong TEXT, note TEXT, by TEXT NOT NULL DEFAULT 'you', student_override INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL, updated_at TEXT
);
CREATE TABLE notes (
    id TEXT PRIMARY KEY, kind TEXT NOT NULL DEFAULT 'note' CHECK (kind IN ('note','learned')), text TEXT NOT NULL, by TEXT NOT NULL DEFAULT 'you',
    question_id TEXT, answer_id TEXT, topic TEXT, thread_id TEXT, created_at TEXT NOT NULL, updated_at TEXT, deleted_at TEXT
);
CREATE TABLE scores (
    id TEXT PRIMARY KEY, exam_id TEXT NOT NULL, date TEXT NOT NULL, name TEXT NOT NULL, total INTEGER, sections_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL
);

-- ---- words ----
CREATE TABLE words (
    id TEXT PRIMARY KEY, exam_id TEXT NOT NULL, word TEXT NOT NULL, pos TEXT, meaning TEXT, examples_json TEXT NOT NULL DEFAULT '[]', near_json TEXT NOT NULL DEFAULT '[]',
    list TEXT, rank INTEGER, origin TEXT NOT NULL DEFAULT 'you' CHECK (origin IN ('pack','you','chat')), added_at TEXT NOT NULL, hidden_at TEXT,
    stage INTEGER NOT NULL DEFAULT 0, ease REAL NOT NULL DEFAULT 2.5, days REAL NOT NULL DEFAULT 0, due_at TEXT, last_at TEXT, UNIQUE (exam_id, word)
);
CREATE INDEX words_due ON words(exam_id, due_at);
CREATE TABLE word_reviews (id INTEGER PRIMARY KEY AUTOINCREMENT, word_id TEXT NOT NULL REFERENCES words(id) ON DELETE CASCADE, at TEXT NOT NULL, grade TEXT NOT NULL, ms INTEGER, request TEXT UNIQUE);

-- ---- chat ----
CREATE TABLE chats (
    id TEXT PRIMARY KEY, title TEXT NOT NULL DEFAULT 'New chat', provider TEXT NOT NULL, model TEXT NOT NULL, effort TEXT, status TEXT NOT NULL DEFAULT 'idle',
    session_ref TEXT, last_screen TEXT, about_json TEXT, side_of_json TEXT, skills_json TEXT NOT NULL DEFAULT '[]', source_json TEXT,
    unread INTEGER NOT NULL DEFAULT 0, archived_at TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE chat_events (thread_id TEXT NOT NULL REFERENCES chats(id) ON DELETE CASCADE, seq INTEGER NOT NULL, at TEXT NOT NULL, ev_json TEXT NOT NULL, PRIMARY KEY (thread_id, seq)) WITHOUT ROWID;
CREATE TABLE chat_sent (thread_id TEXT NOT NULL REFERENCES chats(id) ON DELETE CASCADE, turn_id TEXT NOT NULL, sent_json TEXT NOT NULL, PRIMARY KEY (thread_id, turn_id));
CREATE TABLE attachments (id TEXT PRIMARY KEY, name TEXT NOT NULL, type TEXT NOT NULL, size INTEGER NOT NULL, path TEXT NOT NULL, created_at TEXT NOT NULL);

-- ---- the rest ----
CREATE TABLE feedback (
    id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK (kind IN ('question','app')), question_id TEXT, thread_id TEXT, text TEXT NOT NULL, screen TEXT,
    by TEXT NOT NULL DEFAULT 'you', created_at TEXT NOT NULL, resolved_at TEXT
);
CREATE TABLE imports (
    id TEXT PRIMARY KEY, kind TEXT NOT NULL DEFAULT 'answers' CHECK (kind IN ('answers','chats')), source TEXT NOT NULL, name TEXT, file_hash TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'draft' CHECK (state IN ('draft','saved','undone')), mapping_json TEXT, rows_json TEXT,   -- rows_json is cleared on save
    rows_added INTEGER NOT NULL DEFAULT 0, rows_skipped INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL
);
CREATE TABLE jobs (
    id TEXT PRIMARY KEY, kind TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'running' CHECK (state IN ('running','done','failed')), done INTEGER NOT NULL DEFAULT 0,
    total INTEGER, note TEXT, result_json TEXT, error_json TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);

-- ---- carry 0.1 records over ----
INSERT INTO families(id, exam_id, kind) SELECT 'i:' || id, exam_id, 'item' FROM old_questions;
INSERT INTO questions(id, exam_id, section, type, difficulty, stem, choices_json, key_json, explanation_json, origin, source_json, family, hash, p_takers, multi_part, playable, created_at)
SELECT id, exam_id, section, qtype, difficulty, prompt,
    COALESCE((SELECT json_group_array(json_object('id', substr(value, 1, 1), 'text', ltrim(substr(value, 3)))) FROM json_each(choices_json)), '[]'),
    CASE WHEN answer_key IS NULL OR answer_key = '' THEN NULL ELSE json_quote(answer_key) END,
    CASE WHEN explanation IS NULL THEN '{}' ELSE json_object('full', explanation) END, 'logged', json_object('name', source, 'url', source_url),
    'i:' || id, 'i:' || id, p_takers, multi_part, (prompt IS NOT NULL AND answer_key IS NOT NULL AND choices_json != '[]'), strftime('%Y-%m-%dT%H:%M:%S+00:00','now') FROM old_questions;
INSERT INTO answers(id, question_id, family, exam_id, session_id, answered_at, given_json, correct, parts_json, seconds, clock, mode, first_sight, aided, confidence,
    struck_json, source, section_position, platform_test_id, session_started_at, session_ended_at)
SELECT id, question_id, 'i:' || question_id, exam_id, session_id, answered_at, CASE WHEN given IS NULL THEN NULL ELSE json_quote(given) END, correct, parts_json, seconds, clock, mode,
    NOT EXISTS (SELECT 1 FROM old_attempts e WHERE e.question_id = a.question_id AND e.answered_at < a.answered_at), aided, confidence,
    eliminated_json, source, section_position, platform_test_id, session_started_at, session_ended_at FROM old_attempts a;
INSERT INTO exposures(family, question_id, at, kind, correct) SELECT family, question_id, answered_at, 'answered', correct FROM answers ORDER BY answered_at;
INSERT INTO reviews(answer_id, cause, secondary_cause, stage, severity, evidence, fix, why_correct, why_given_wrong, by, student_override, created_at)
SELECT attempt_id, cause, secondary_cause, stage, severity, evidence, fix, why_correct, why_given_wrong, by, student_override, created_at FROM old_diagnoses;
INSERT INTO notes(id, text, by, question_id, answer_id, created_at)
SELECT 'n' || id, text, CASE author WHEN 'student' THEN 'you' ELSE author END, question_id, attempt_id, created_at FROM old_notes;
INSERT INTO imports(id, source, file_hash, state, rows_added, rows_skipped, created_at) SELECT 'i' || id, source, file_hash, 'saved', rows_added, rows_skipped, created_at FROM old_imports;
DROP TABLE old_notes; DROP TABLE old_diagnoses; DROP TABLE old_attempts; DROP TABLE old_questions; DROP TABLE old_imports; DROP TABLE timer_runs;
