from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from telethon.sessions import SQLiteSession
from telethon.sessions.sqlite import CURRENT_VERSION

from shopbot.legacy_accounts.session_format import prepare_session


class SessionFormatTests(unittest.TestCase):
    def test_current_session_is_used_directly(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'current.session'
            session = SQLiteSession(str(path))
            session.close()
            before = path.read_bytes()
            self.assertEqual(prepare_session(path), path)
            self.assertEqual(path.read_bytes(), before)

    def test_legacy_copy_preserves_authorization_and_original_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'old.session'
            key = bytes(range(256))
            with closing(sqlite3.connect(path)) as db:
                db.executescript('''CREATE TABLE version(version INTEGER); INSERT INTO version VALUES (7);
                    CREATE TABLE sessions(auth_key BLOB, port INTEGER, dc_id INTEGER, server_address TEXT);''')
                db.execute('INSERT INTO sessions VALUES (?,443,2,?)', (key, '203.0.113.10'))
                db.commit()
            before = path.read_bytes()
            converted = prepare_session(path)
            self.assertNotEqual(converted, path)
            self.assertEqual(path.read_bytes(), before)
            session = SQLiteSession(str(converted))
            try:
                self.assertEqual(session.auth_key.key, key)
                self.assertEqual(session.server_address, '203.0.113.10')
                self.assertEqual(session.dc_id, 2)
            finally:
                session.close()
            self.assertEqual(prepare_session(path), converted)
            converted.write_bytes(b'broken derived copy')
            repaired = prepare_session(path)
            self.assertEqual(repaired, converted)
            self.assertEqual(path.read_bytes(), before)
            session = SQLiteSession(str(repaired))
            try:
                self.assertEqual(session.auth_key.key, key)
            finally:
                session.close()

    def test_committed_wal_data_is_included_in_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'wal.session'
            with closing(sqlite3.connect(path)) as db:
                db.execute('PRAGMA journal_mode=WAL')
                db.executescript('''CREATE TABLE version(version INTEGER); INSERT INTO version VALUES (7);
                    CREATE TABLE sessions(dc_id INTEGER, server_address TEXT, port INTEGER, auth_key BLOB);''')
                db.execute('INSERT INTO sessions VALUES (2,?,443,?)', ('203.0.113.10', b'wal-key'))
                db.commit()
                converted = prepare_session(path)
                with closing(sqlite3.connect(converted)) as copy:
                    self.assertEqual(copy.execute('SELECT auth_key FROM sessions').fetchone()[0], b'wal-key')
                    self.assertEqual(copy.execute('SELECT version FROM version').fetchone()[0], CURRENT_VERSION)

    def test_unrecognized_layout_is_rejected_without_changing_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'invalid.session'
            with closing(sqlite3.connect(path)) as db:
                db.execute('CREATE TABLE sessions(value TEXT)')
            before = path.read_bytes()
            with self.assertRaises(ValueError):
                prepare_session(path)
            self.assertEqual(path.read_bytes(), before)
