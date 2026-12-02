import os
import sqlite3
from pathlib import Path

DATABASE_URL = os.environ.get('DATABASE_URL') or os.environ.get('POSTGRES_URL')
DATABASE_PATH = Path(__file__).resolve().parent / 'chat.db'

if DATABASE_URL:
    import psycopg

    class PostgresCursor(psycopg.Cursor):
        def execute(self, query, params=None, **kwargs):
            return super().execute(query.replace('?', '%s'), params, **kwargs)


def connect_db():
    if DATABASE_URL:
        return psycopg.connect(DATABASE_URL, cursor_factory=PostgresCursor, connect_timeout=8)
    return sqlite3.connect(DATABASE_PATH)
