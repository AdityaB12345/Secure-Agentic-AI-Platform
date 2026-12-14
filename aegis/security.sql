CREATE TABLE IF NOT EXISTS login_codes (
    digest TEXT PRIMARY KEY, profile TEXT NOT NULL, expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY, profile TEXT NOT NULL, status TEXT NOT NULL, expires INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY, session TEXT NOT NULL, scope TEXT NOT NULL, closed INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS delegations (
    task TEXT NOT NULL, agent TEXT NOT NULL, tool TEXT NOT NULL, stage TEXT NOT NULL, PRIMARY KEY(task, agent)
);
CREATE TABLE IF NOT EXISTS approvals (
    id TEXT PRIMARY KEY, session TEXT NOT NULL, task TEXT NOT NULL, agent TEXT NOT NULL,
    tool TEXT NOT NULL, resource TEXT NOT NULL, arguments TEXT NOT NULL,
    expires INTEGER NOT NULL, status TEXT NOT NULL, UNIQUE(task, agent)
);
CREATE TABLE IF NOT EXISTS mock_actions (
    id INTEGER PRIMARY KEY, approval TEXT UNIQUE NOT NULL, action TEXT NOT NULL,
    resource TEXT NOT NULL, requested_by TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY, timestamp INTEGER NOT NULL, session TEXT NOT NULL,
    task TEXT NOT NULL, actor TEXT NOT NULL, initiating_user TEXT NOT NULL,
    action TEXT NOT NULL, resource TEXT NOT NULL, decision TEXT NOT NULL,
    reasons TEXT NOT NULL, score INTEGER NOT NULL, records INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS audit_behavior ON audit(session, actor, timestamp);
