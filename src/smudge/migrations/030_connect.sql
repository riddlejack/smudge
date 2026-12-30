-- The apps we have been used from. One row per app, so Sources can say when each one last asked for something.
CREATE TABLE mcp_clients (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, version TEXT, transport TEXT NOT NULL, first_at TEXT NOT NULL, last_at TEXT NOT NULL, calls INTEGER NOT NULL DEFAULT 0
);
