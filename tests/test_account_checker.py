import asyncio
from datetime import datetime, timedelta, timezone
import tempfile
import sqlite3
import shutil
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from telethon.errors import FloodWaitError
from shopbot import db, check_store
from shopbot.account_checker import AccountChecker
from shopbot.check_results import outcome
from shopbot.config import Settings
from shopbot.session_flow import ShopSessionManager
from shopbot.session_access import track_client


class CheckerTests(unittest.IsolatedAsyncioTestCase):
    async def test_unlimited_department_listing_keeps_last_department(self):
        rows = await db.list_product_departments(country='USA', limit=-1, available_only=True)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['sample_product_id'], 1)

    async def test_import_success_is_reused_without_changing_its_timestamp(self):
        result = outcome('authorized')
        self.assertTrue(await check_store.record_import_check(1, 'unused.session', result))
        cached = await self.checker.check_product(1, force=False)
        self.assertTrue(cached['cached'])
        self.assertEqual(cached['checked_at'], result['checked_at'])
        self.manager._probe_session_file.assert_not_awaited()

    async def test_import_result_cannot_replace_newer_check_or_wrong_session(self):
        result = outcome('authorized')
        self.assertFalse(await check_store.record_import_check(1, 'other.session', result))
        ticket = await check_store.acquire_check(1)
        self.assertFalse(await check_store.record_import_check(1, 'unused.session', result))
        self.assertEqual((await self.record())['lease_owner'], ticket['owner'])

    async def test_adapter_does_not_turn_rpc_failure_into_unauthorized(self):
        path = Path(self.tmp.name) / 'adapter.session'
        conn = sqlite3.connect(path)
        try:
            conn.execute('CREATE TABLE sessions(auth_key BLOB)')
            conn.execute('INSERT INTO sessions VALUES (?)', (b'key',))
            conn.commit()
        finally:
            conn.close()
        manager = ShopSessionManager(Settings(bot_token='test', admin_ids={1}, api_id=1, api_hash='hash'))
        client = SimpleNamespace(get_me=AsyncMock(side_effect=TimeoutError('private data')),
                                 is_user_authorized=AsyncMock(return_value=False),
                                 disconnect=AsyncMock(), session=SimpleNamespace(close=Mock()))
        with patch.object(manager, '_build_client', side_effect=lambda *a, **k: track_client(client)), \
             patch.object(manager, '_connect_with_backoff', AsyncMock()), \
             patch.object(manager, '_load_login_proxy', return_value=None):
            result = await manager.verify_session_file_alive(path, {'app_id': 1, 'app_hash': 'hash'})
        self.assertEqual(result['check_state'], 'temporary_error')
        self.assertFalse(result['dead'])
        self.assertIn('чтение профиля', result['error'])
        self.assertNotIn('private data', result['error'])
        client.is_user_authorized.assert_not_awaited()
        client.session.close.assert_called_once()

    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = patch.object(db, 'DB_PATH', Path(self.tmp.name) / 'shop.db')
        patcher.start()
        self.addCleanup(patcher.stop)
        await db.init_db()
        async with db.get_db_conn() as conn:
            await conn.execute("""INSERT INTO products(product_id,title,country,price,session_path,created_by,created_at)
                VALUES (1,'Test','USA',10,'unused.session',1,?)""", (db.utcnow(),))
            await conn.commit()
        settings = SimpleNamespace(account_check_concurrency=1, account_check_timeout=2,
                                   account_check_queue_timeout=1, account_check_max_age=300)
        self.manager = SimpleNamespace(settings=settings, _load_product_proxy=AsyncMock(return_value=None),
                                       _probe_session_file=AsyncMock(return_value=outcome('authorized', user_id=1)))
        self.checker = AccountChecker(self.manager)

    async def record(self):
        async with db.get_db_conn() as conn:
            async with conn.execute('SELECT * FROM account_checks WHERE product_id=1') as cursor:
                return dict(await cursor.fetchone())

    async def test_temporary_failure_preserves_inventory_and_last_success(self):
        await self.checker.check_product(1)
        successful = await self.record()
        self.manager._probe_session_file.side_effect = TimeoutError('secret must not be persisted')
        result = await self.checker.check_product(1)
        self.assertEqual(result['check_state'], 'temporary_error')
        self.assertFalse(result['dead'])
        self.assertNotIn('secret', str(result))
        self.assertEqual((await self.record())['last_authorized_at'], successful['last_authorized_at'])
        self.assertEqual((await db.get_product(1))['status'], 'available')

    async def test_flood_wait_is_persisted_and_no_new_connection_is_started(self):
        self.manager._probe_session_file.side_effect = FloodWaitError(request=None, capture=60)
        result = await self.checker.check_product(1)
        self.assertEqual(result['error_code'], 'FLOOD_WAIT')
        retry = await self.checker.check_product(1)
        self.assertEqual(retry['error_code'], 'RETRY_LATER')
        self.assertEqual(retry['retry_at'], result['retry_at'])
        self.manager._probe_session_file.assert_awaited_once()

    async def test_duplicate_checks_do_not_open_a_second_connection(self):
        entered, release = asyncio.Event(), asyncio.Event()
        async def probe(*args, **kwargs):
            entered.set()
            await release.wait()
            return outcome('authorized')
        self.manager._probe_session_file.side_effect = probe
        first = asyncio.create_task(self.checker.check_product(1))
        await entered.wait()
        second = await self.checker.check_product(1)
        self.assertEqual(second['error_code'], 'CHECK_BUSY')
        release.set()
        self.assertTrue((await first)['alive'])
        self.manager._probe_session_file.assert_awaited_once()

    async def test_cancel_releases_ownership_and_slot(self):
        entered = asyncio.Event()
        async def probe(*args, **kwargs):
            entered.set()
            await asyncio.Event().wait()
        self.manager._probe_session_file.side_effect = probe
        task = asyncio.create_task(self.checker.check_product(1))
        await entered.wait()
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertIsNone((await self.record())['lease_owner'])
        self.manager._probe_session_file.side_effect = None
        self.assertTrue((await self.checker.check_product(1))['alive'])

    async def test_stale_worker_cannot_overwrite_new_owner(self):
        first = await check_store.acquire_check(1)
        async with db.get_db_conn() as conn:
            await conn.execute('UPDATE account_checks SET lease_until=? WHERE product_id=1',
                               ((datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat(),))
            await conn.commit()
        second = await check_store.acquire_check(1)
        self.assertFalse(await check_store.finish_check(1, first['owner'], first['version'], outcome('unauthorized')))
        self.assertTrue(await check_store.finish_check(1, second['owner'], second['version'], outcome('authorized')))
        self.assertEqual((await self.record())['state'], 'authorized')

    async def test_purchase_conflicts_with_active_check_without_charging(self):
        await db.upsert_user(10, '', 'Buyer')
        await db.add_balance(10, 100, 'topup', 'test')
        ticket = await check_store.acquire_check(1)
        result = await db.purchase_product(10, 1)
        self.assertFalse(result.ok)
        self.assertEqual(await db.get_balance(10), 100)
        await check_store.finish_check(1, ticket['owner'], ticket['version'], outcome('authorized'))
        self.assertTrue((await db.purchase_product(10, 1)).ok)
        check = await self.checker.check_product(1)
        self.assertEqual(check['error_code'], 'INVENTORY_UNAVAILABLE')
        self.manager._probe_session_file.assert_not_awaited()

    async def test_inventory_change_invalidates_pending_result(self):
        ticket = await check_store.acquire_check(1)
        async with db.get_db_conn() as conn:
            await conn.execute("UPDATE products SET status='removed' WHERE product_id=1")
            await conn.commit()
        self.assertFalse(await check_store.finish_check(1, ticket['owner'], ticket['version'], outcome('authorized')))
        self.assertEqual((await db.get_product(1))['status'], 'removed')

    async def test_fresh_result_keeps_original_timestamp(self):
        first = await self.checker.check_product(1)
        second = await self.checker.check_product(1, force=False)
        self.assertTrue(second['cached'])
        self.assertEqual(second['checked_at'], first['checked_at'])
        self.manager._probe_session_file.assert_awaited_once()

    async def test_import_flood_wait_is_shared_by_copies_of_authorization(self):
        path = Path(self.tmp.name) / 'account.session'
        conn = sqlite3.connect(path)
        try:
            conn.execute('CREATE TABLE sessions(auth_key BLOB)')
            conn.execute('INSERT INTO sessions VALUES (?)', (b'test-key',))
            conn.commit()
        finally:
            conn.close()
        copy = Path(self.tmp.name) / 'copy.session'
        shutil.copy2(path, copy)
        self.manager._probe_session_file.side_effect = FloodWaitError(request=None, capture=60)
        first = await self.checker.check_file(path)
        second = await self.checker.check_file(copy)
        self.assertEqual(first['error_code'], 'FLOOD_WAIT')
        self.assertEqual(second['retry_at'], first['retry_at'])
        self.manager._probe_session_file.assert_awaited_once()
