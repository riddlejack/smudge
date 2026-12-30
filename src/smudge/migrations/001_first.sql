CREATE TABLE IF NOT EXISTS profile (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    exam_id TEXT NOT NULL,
    display_name TEXT NOT NULL DEFAULT 'Student',
    target_score TEXT,
    test_date TEXT,
    hours_per_week REAL DEFAULT 10.0,
    timezone TEXT NOT NULL DEFAULT 'UTC',
    is_sample INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS questions (
    id TEXT PRIMARY KEY, exam_id TEXT NOT NULL, section TEXT NOT NULL, qtype TEXT NOT NULL, difficulty INTEGER NOT NULL,
    source TEXT NOT NULL, source_url TEXT, prompt TEXT, choices_json TEXT NOT NULL DEFAULT '[]', answer_key TEXT,
    explanation TEXT, multi_part INTEGER NOT NULL DEFAULT 0, p_takers REAL
);
CREATE TABLE IF NOT EXISTS attempts (
    id TEXT PRIMARY KEY, question_id TEXT NOT NULL REFERENCES questions(id), exam_id TEXT NOT NULL, session_id TEXT NOT NULL,
    answered_at TEXT NOT NULL, given TEXT, correct INTEGER, seconds INTEGER, clock TEXT NOT NULL, mode TEXT NOT NULL,
    source TEXT NOT NULL, confidence TEXT, aided INTEGER NOT NULL DEFAULT 0, eliminated_json TEXT NOT NULL DEFAULT '[]',
    parts_json TEXT NOT NULL DEFAULT '{}', section_position INTEGER, platform_test_id TEXT, session_started_at TEXT,
    session_ended_at TEXT
);
CREATE TABLE IF NOT EXISTS diagnoses (
    attempt_id TEXT PRIMARY KEY REFERENCES attempts(id), cause TEXT NOT NULL, secondary_cause TEXT, stage TEXT NOT NULL,
    severity TEXT NOT NULL, evidence TEXT NOT NULL, fix TEXT NOT NULL, why_correct TEXT, why_given_wrong TEXT,
    by TEXT NOT NULL DEFAULT 'coach', student_override INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS coach_notes (
    id TEXT PRIMARY KEY, day TEXT NOT NULL, session_id TEXT, summary TEXT NOT NULL, do_next TEXT NOT NULL,
    tokens_json TEXT NOT NULL DEFAULT '{}', raw_template TEXT, backend TEXT NOT NULL DEFAULT 'coach', created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT, question_id TEXT REFERENCES questions(id), attempt_id TEXT REFERENCES attempts(id),
    author TEXT NOT NULL DEFAULT 'student', text TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS imports (
    id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT NOT NULL, file_hash TEXT NOT NULL, rows_added INTEGER NOT NULL,
    rows_skipped INTEGER NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS timer_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT, exam_id TEXT NOT NULL, started_at TEXT NOT NULL, ended_at TEXT NOT NULL,
    sections_completed INTEGER NOT NULL, notes TEXT
);
