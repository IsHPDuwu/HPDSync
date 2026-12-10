import sqlite3
import threading
import time


class Database:
    def __init__(self, path):
        self.lock = threading.Lock()
        self.connection = sqlite3.connect(path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript('''
            PRAGMA journal_mode=WAL;
            PRAGMA synchronous=NORMAL;
            CREATE TABLE IF NOT EXISTS sync_records (
                task_id TEXT NOT NULL, target_signature TEXT NOT NULL,
                rel_path TEXT NOT NULL, local_mtime REAL NOT NULL,
                file_size INTEGER NOT NULL, sha256 TEXT, last_synced REAL NOT NULL,
                local_deleted INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (task_id, target_signature, rel_path)
            );
        ''')

    def records(self, key):
        with self.lock:
            rows = self.connection.execute(
                'SELECT * FROM sync_records WHERE task_id=? AND target_signature=?', key
            ).fetchall()
        return {row['rel_path']: row for row in rows}

    def save(self, key, rel, stat, digest):
        with self.lock, self.connection:
            self.connection.execute('''
                INSERT INTO sync_records VALUES (?, ?, ?, ?, ?, ?, ?, 0)
                ON CONFLICT(task_id, target_signature, rel_path) DO UPDATE SET
                    local_mtime=excluded.local_mtime, file_size=excluded.file_size,
                    sha256=excluded.sha256, last_synced=excluded.last_synced, local_deleted=0
            ''', (*key, rel, stat.st_mtime, stat.st_size, digest, time.time()))

    def deleted(self, key, rel, keep):
        query = ('UPDATE sync_records SET local_deleted=1' if keep else 'DELETE FROM sync_records')
        with self.lock, self.connection:
            self.connection.execute(query + ' WHERE task_id=? AND target_signature=? AND rel_path=?',
                                    (*key, rel))

    def close(self):
        with self.lock:
            self.connection.close()
