"""Transactional document storage for the loopback-only preview.

This adapter is NOT the production database. Firestore and Firebase identity
remain required before any remote deployment or device synchronisation.
"""
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path


class PreviewStore:
    def __init__(self, path):
        self.path = str(path)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.transaction() as tx:
            tx.db.execute('CREATE TABLE IF NOT EXISTS documents (collection TEXT, id TEXT, body TEXT NOT NULL, PRIMARY KEY(collection,id))')
        Path(path).chmod(0o600)

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=10)
        try:
            db.execute('BEGIN IMMEDIATE')
            yield Documents(db)
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()


class Documents:
    def __init__(self, db):
        self.db = db

    def get(self, collection, key):
        row = self.db.execute('SELECT body FROM documents WHERE collection=? AND id=?', (collection, key)).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, collection, key, value):
        self.db.execute('INSERT INTO documents VALUES (?,?,?) ON CONFLICT(collection,id) DO UPDATE SET body=excluded.body',
                        (collection, key, json.dumps(value, ensure_ascii=False)))

    def all(self, collection, limit=2000):
        rows = self.db.execute('SELECT body FROM documents WHERE collection=? ORDER BY rowid DESC LIMIT ?', (collection, limit)).fetchall()
        return [json.loads(row[0]) for row in rows]

    def delete(self, collection, key):
        self.db.execute('DELETE FROM documents WHERE collection=? AND id=?', (collection, key))
