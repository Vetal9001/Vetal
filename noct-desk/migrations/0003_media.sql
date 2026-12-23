-- Pictures of planned posts, so a new post needs no deploy. Served by the Worker at /media/db-<name>.
CREATE TABLE IF NOT EXISTS media (name TEXT PRIMARY KEY, data TEXT NOT NULL, created_at TEXT NOT NULL);
