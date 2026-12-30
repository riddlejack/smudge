-- Question cards the tutor made in a chat. The key stays here until the student answers.
CREATE TABLE chat_cards (
    thread_id TEXT NOT NULL REFERENCES chats(id) ON DELETE CASCADE, show_id TEXT NOT NULL, spec_json TEXT NOT NULL, title TEXT, picked_json TEXT, correct INTEGER,
    told INTEGER NOT NULL DEFAULT 0, answered_at TEXT, PRIMARY KEY (thread_id, show_id)
);
ALTER TABLE chats ADD COLUMN titled INTEGER NOT NULL DEFAULT 0;             -- 1: named by the person or already named from the first message
ALTER TABLE chats ADD COLUMN skills_sent_json TEXT NOT NULL DEFAULT '[]';   -- skills the model has been given in this session
