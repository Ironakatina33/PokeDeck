CREATE TABLE IF NOT EXISTS presence (
 room TEXT NOT NULL, id TEXT NOT NULL, secret TEXT NOT NULL,
 name TEXT NOT NULL, game TEXT NOT NULL, seen INTEGER NOT NULL,
 PRIMARY KEY(room,id)
);
CREATE INDEX IF NOT EXISTS presence_seen ON presence(room,seen);
