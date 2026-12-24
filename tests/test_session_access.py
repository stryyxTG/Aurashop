import asyncio
import sqlite3
import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
import sys
import subprocess
from unittest.mock import AsyncMock, Mock

from shopbot.session_access import close_session_client, serialized_session, track_client, session_lock, SessionLock


class SessionAccessTests(unittest.IsolatedAsyncioTestCase):
    async def test_another_process_blocks_connection_and_crash_releases_lock(self):
        key = "test-process-lock-" + __import__('uuid').uuid4().hex
        script = """import asyncio, sys
from pathlib import Path
from shopbot.session_access import SessionLock
async def hold():
    async with SessionLock(sys.argv[1]):
        Path(sys.argv[2]).write_text('ready')
        await asyncio.Event().wait()
asyncio.run(hold())
"""
        script = 'import sys\nsys.path[:0] = ' + repr(sys.path) + '\n' + script
        with tempfile.TemporaryDirectory() as tmp:
            ready = Path(tmp) / 'ready'
            errors = Path(tmp) / 'errors'
            with errors.open('w') as stream:
                child = subprocess.Popen([sys.executable, '-u', '-c', script, key, str(ready)],
                                         stdout=subprocess.DEVNULL, stderr=stream)
                try:
                    for _ in range(100):
                        if ready.exists() or child.poll() is not None:
                            break
                        await asyncio.sleep(0.05)
                    self.assertTrue(ready.exists(), errors.read_text())
                    contender = SessionLock(key)
                    with self.assertRaises(asyncio.TimeoutError):
                        await asyncio.wait_for(contender.__aenter__(), 0.2)
                    self.assertFalse(contender.locked())
                finally:
                    if child.poll() is None:
                        child.terminate()
                    child.wait(timeout=5)
            async with SessionLock(key):
                pass

    async def test_explicit_close_does_not_close_twice_or_skip_other_clients(self):
        clients = [SimpleNamespace(disconnect=AsyncMock(), session=SimpleNamespace(close=Mock()))
                   for _ in range(3)]

        class Manager:
            @serialized_session(raw_path=True)
            async def run(self, session_path):
                for client in clients:
                    track_client(client)
                await close_session_client(clients[0])

        await Manager().run("test.session")
        for client in clients:
            client.disconnect.assert_awaited_once()
            client.session.close.assert_called_once()

    async def test_cancelled_operation_releases_client_and_lock(self):
        entered = asyncio.Event()
        client = SimpleNamespace(disconnect=AsyncMock(), session=SimpleNamespace(close=Mock()))

        class Manager:
            @serialized_session(raw_path=True)
            async def run(self, session_path):
                track_client(client)
                entered.set()
                await asyncio.Event().wait()

        task = asyncio.create_task(Manager().run("cancelled.session"))
        await entered.wait()
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        client.session.close.assert_called_once()
        self.assertFalse(session_lock("cancelled.session").locked())

    async def test_offline_client_releases_real_sqlite_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "account.session"
            owner = sqlite3.connect(path)
            owner.execute("CREATE TABLE sessions(value INTEGER)")
            owner.execute("INSERT INTO sessions VALUES (1)")
            other = sqlite3.connect(path, timeout=0)
            try:
                with self.assertRaises(sqlite3.OperationalError):
                    other.execute("DELETE FROM sessions")
                client = SimpleNamespace(disconnect=AsyncMock(), session=owner)
                await close_session_client(client)
                other.execute("INSERT INTO sessions VALUES (2)")
                other.commit()
            finally:
                other.close()
                owner.close()

    async def test_same_path_serialized_and_exception_cleanup(self):
        entered = asyncio.Event()
        release = asyncio.Event()
        events = []
        clients = []

        class Manager:
            async def _get_product_session_path(self, product_id):
                return "same.session"

            @serialized_session()
            async def run(self, product_id):
                from unittest.mock import Mock
                client = SimpleNamespace(disconnect=AsyncMock(), session=SimpleNamespace(close=Mock()))
                track_client(client)
                clients.append(client)
                events.append(product_id)
                if product_id == 1:
                    entered.set()
                    await release.wait()
                    raise RuntimeError("connect failed")

        manager = Manager()
        first = asyncio.create_task(manager.run(1))
        await entered.wait()
        second = asyncio.create_task(manager.run(2))
        await asyncio.sleep(0)
        self.assertEqual(events, [1])
        release.set()
        results = await asyncio.gather(first, second, return_exceptions=True)
        self.assertIsInstance(results[0], RuntimeError)
        self.assertEqual(events, [1, 2])
        for client in clients:
            client.session.close.assert_called_once()
        self.assertIs(session_lock("same"), session_lock("same.session"))

    async def test_disconnect_failure_still_closes(self):
        from unittest.mock import Mock
        client = SimpleNamespace(disconnect=AsyncMock(side_effect=RuntimeError("failed")),
                                 session=SimpleNamespace(close=Mock()))
        with self.assertLogs("shopbot.session_access", level="WARNING"):
            await close_session_client(client)
        client.session.close.assert_called_once()
