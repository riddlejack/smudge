-- Core: what the dealer, sections, words and undo need beyond 002.
ALTER TABLE cards ADD COLUMN revealed_at TEXT;                              -- gave up and looked
ALTER TABLE cards ADD COLUMN aided INTEGER NOT NULL DEFAULT 0;              -- the tutor helped before the answer
ALTER TABLE cards ADD COLUMN blind_json TEXT;                               -- blind review pick, {given, at}
ALTER TABLE exposures ADD COLUMN import_id TEXT;                            -- so undoing an import takes them out
CREATE INDEX exposures_set ON exposures(set_id) WHERE set_id IS NOT NULL;
CREATE INDEX exposures_passage ON exposures(passage_id) WHERE passage_id IS NOT NULL;
CREATE INDEX cards_question ON cards(question_id);
CREATE INDEX answers_import ON answers(import_id) WHERE import_id IS NOT NULL;
ALTER TABLE words ADD COLUMN fsrs_json TEXT;                                -- memory state (fsrs.py). due_at, days and stage repeat what lists need
CREATE TABLE requests (id TEXT PRIMARY KEY, result_json TEXT NOT NULL, at TEXT NOT NULL);     -- one tap, one result, for routes without a table of their own
