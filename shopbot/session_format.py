"""Prepare a compatible SQLite copy without changing the imported session."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import tempfile

from telethon.sessions.sqlite import CURRENT_VERSION

SESSION_COLUMNS = ('dc_id', 'server_address', 'port', 'auth_key', 'takeout_id', 'tmp_auth_key')


def _layout(db):
    columns = tuple(row[1] for row in db.execute('PRAGMA table_info(sessions)'))
    try:
        versions = db.execute('SELECT version FROM version').fetchall()
    except sqlite3.DatabaseError:
        versions = []
    return columns, versions


def prepare_session(session_path):
    source = Path(session_path)
    if not source.is_file():
        return source
    with closing(sqlite3.connect(source.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        columns, versions = _layout(db)
        if columns == SESSION_COLUMNS and versions == [(CURRENT_VERSION,)]:
            return source
        if not set(SESSION_COLUMNS[:4]).issubset(columns):
            raise ValueError('Неподдерживаемая структура SQLite-сессии.')
        target = source.with_name(source.stem + '.telethon.session')
        newest_source = max(path.stat().st_mtime_ns for path in
                            (source, Path(str(source) + '-wal'), Path(str(source) + '-journal')) if path.exists())
        if target.exists() and target.stat().st_mtime_ns >= newest_source:
            try:
                with closing(sqlite3.connect(target.resolve().as_uri() + '?mode=ro', uri=True)) as cached:
                    if _layout(cached) == (SESSION_COLUMNS, [(CURRENT_VERSION,)]):
                        return target
            except sqlite3.DatabaseError:
                # The derived copy is disposable; rebuild it from the intact input.
                pass
        fd, temporary = tempfile.mkstemp(prefix='.session-copy-', suffix='.session', dir=source.parent)
        os.close(fd)
        temporary = Path(temporary)
        try:
            with closing(sqlite3.connect(temporary)) as copy:
                # SQLite backup includes committed WAL data, unlike copying just the main file.
                db.backup(copy)
                selected = ', '.join(key if key in columns else 'NULL' for key in SESSION_COLUMNS)
                rows = copy.execute('SELECT ' + selected + ' FROM sessions').fetchall()
                copy.execute('DROP TABLE sessions')
                copy.execute('''CREATE TABLE sessions(dc_id INTEGER PRIMARY KEY, server_address TEXT,
                    port INTEGER, auth_key BLOB, takeout_id INTEGER, tmp_auth_key BLOB)''')
                copy.executemany('INSERT INTO sessions VALUES (?,?,?,?,?,?)', rows)
                copy.execute('DROP TABLE IF EXISTS version')
                copy.execute('CREATE TABLE version(version INTEGER PRIMARY KEY)')
                copy.execute('INSERT INTO version VALUES (?)', (CURRENT_VERSION,))
                copy.commit()
            temporary.replace(target)
            return target
        finally:
            temporary.unlink(missing_ok=True)
