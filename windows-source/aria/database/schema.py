"""
Database Schema for ARIA.
Provides SQLite tables for persistent conversations, task queues, execution steps,
tool verification logs, file operations, and remote connections.
"""

SCHEMA_SQL = """
-- 1. Conversation History
CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    role TEXT NOT NULL, -- 'user', 'assistant', 'system', 'tool'
    content TEXT NOT NULL,
    tokens_used INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_conv_session ON conversations(session_id);

-- 2. Tasks Master Table
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    goal TEXT NOT NULL,
    status TEXT NOT NULL, -- 'PENDING', 'PLANNING', 'RUNNING', 'PAUSED', 'VERIFIED', 'COMPLETED', 'FAILED', 'BLOCKED', 'CANCELLED'
    priority INTEGER DEFAULT 1,
    retry_count INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    summary TEXT,
    error_message TEXT
);
CREATE INDEX IF NOT EXISTS idx_tasks_status ON tasks(status);
CREATE INDEX IF NOT EXISTS idx_tasks_created ON tasks(created_at);

-- 3. Execution Steps
CREATE TABLE IF NOT EXISTS task_steps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL,
    step_index INTEGER NOT NULL,
    action TEXT NOT NULL,
    target TEXT,
    params_json TEXT,
    status TEXT NOT NULL, -- 'PENDING', 'RUNNING', 'COMPLETED', 'FAILED', 'SKIPPED'
    verification_status TEXT DEFAULT 'UNVERIFIED', -- 'UNVERIFIED', 'VERIFIED_SUCCESS', 'VERIFIED_FAILURE'
    result_json TEXT,
    observation_summary TEXT,
    screenshot_path TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    finished_at TIMESTAMP,
    FOREIGN KEY(task_id) REFERENCES tasks(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_steps_task ON task_steps(task_id);

-- 4. User Preferences & Learned Workflows
CREATE TABLE IF NOT EXISTS user_preferences (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    category TEXT DEFAULT 'general',
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 5. File Operation Audit Log
CREATE TABLE IF NOT EXISTS file_operations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    op_type TEXT NOT NULL, -- 'READ', 'WRITE', 'EDIT', 'MOVE', 'COPY', 'DELETE', 'ARCHIVE'
    source_path TEXT NOT NULL,
    dest_path TEXT,
    file_size INTEGER,
    status TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 6. Browser Task History
CREATE TABLE IF NOT EXISTS browser_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT,
    url TEXT NOT NULL,
    title TEXT,
    action TEXT NOT NULL,
    result_summary TEXT,
    screenshot_path TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 7. Remote Task Audit
CREATE TABLE IF NOT EXISTS remote_tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    remote_host TEXT NOT NULL,
    task_id TEXT,
    action TEXT NOT NULL,
    payload_json TEXT,
    status TEXT NOT NULL,
    response_summary TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""
