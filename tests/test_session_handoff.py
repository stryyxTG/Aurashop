import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from shopbot import db
from shopbot.session_access import serialized_session, session_lock
from shopbot.session_handoff import ensure_server_access, mark_handed_off, SessionHandedOffError


class HandoffTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.patch = patch.object(db, "DB_PATH", self.root / "shop.db")
        self.patch.start()
        self.addCleanup(self.patch.stop)
        await db.init_db()
        self.session = self.root / "original.session"
        conn = sqlite3.connect(self.session)
        try:
            conn.execute("CREATE TABLE sessions (auth_key BLOB)")
            conn.execute("INSERT INTO sessions VALUES (?)", (b"test-key",))
            conn.commit()
        finally:
            conn.close()
        self.copy = self.root / "copy.session"
        shutil.copy2(self.session, self.copy)

    async def test_transfer_blocks_original_and_copy_after_database_reopen(self):
        await ensure_server_access(self.session)
        await mark_handed_off(self.session)
        for path in (self.session, self.copy):
            with self.assertRaises(SessionHandedOffError):
                await ensure_server_access(path)
        self.assertTrue(self.session.exists())

    async def test_copies_share_lock_and_cannot_enter_telegram_operation(self):
        self.assertIs(session_lock(self.session), session_lock(self.copy))
        await mark_handed_off(self.session)

        class Manager:
            @serialized_session(raw_path=True)
            async def connect(self, session_path):
                raise AssertionError("Transferred authorization reached operation")

        with self.assertRaises(SessionHandedOffError):
            await Manager().connect(self.copy)
