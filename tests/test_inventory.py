import ast
from contextlib import closing
from dataclasses import replace
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch
import zipfile

from telethon.errors import FloodWaitError
from telethon.sessions import SQLiteSession

from shopbot.catalog import Catalog, CatalogError
from shopbot.config import Settings
from shopbot.inventory import Inventory
from shopbot.inventory_ui import InventoryUI
from shopbot.legacy_accounts import check_store, proxy_store, upload_helpers
from shopbot.legacy_accounts.check_results import outcome
from shopbot.legacy_accounts.session_access import track_client
from shopbot.legacy_accounts.runtime_versions import validate_telegram_runtime

ROOT = Path(__file__).resolve().parents[1]


class ProvenanceTests(unittest.TestCase):
    def test_original_engine_files_and_helpers_are_unchanged(self):
        directory = ROOT / 'shopbot/legacy_accounts'
        manifest = json.loads((directory / 'provenance.json').read_text())
        for name, digest in manifest['files'].items():
            self.assertEqual(hashlib.sha256((directory / name).read_bytes().replace(b'\r\n', b'\n')).hexdigest(), digest, name)
        text = (directory / 'upload_helpers.py').read_text(encoding='utf-8')
        functions = {node.name: ast.get_source_segment(text, node) for node in ast.parse(text).body if isinstance(node, ast.FunctionDef)}
        for entry in manifest['upload_helpers'] + manifest['formatting_helpers']:
            self.assertEqual(hashlib.sha256(functions[entry['name']].encode()).hexdigest(), entry['sha256'])
        validate_telegram_runtime()


class InventoryTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = ROOT / '.preview'
        directory.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=directory)
        self.db = Catalog(Path(self.temp.name) / 'shop.sqlite3')
        await self.db.initialize()
        self.country = await self.db.create_country('США', 1)
        self.department = await self.db.create_department(self.country, 'Стандарт', '1.5', '', 1)
        self.settings = Settings('Shop', '', frozenset({1}), '', 8088, self.db.path, api_id=123, api_hash='test')
        self.inventory = Inventory(self.db, self.settings)
        self.ui = InventoryUI(self.inventory)

    async def asyncTearDown(self):
        await self.inventory.close()
        self.temp.cleanup()

    def session_bytes(self, name='source'):
        path = Path(self.temp.name) / (name + '.session')
        session = SQLiteSession(str(path))
        session.close()
        # Synthetic authorization used only with fake clients; no real account is connected.
        with closing(sqlite3.connect(path)) as db:
            db.execute('DELETE FROM sessions')
            db.execute('INSERT INTO sessions(dc_id,server_address,port,auth_key) VALUES(2,?,443,?)', ('203.0.113.10', b'x' * 256))
            db.commit()
        return path.read_bytes()

    async def upload(self, suffix='one', actor=1):
        identity = await self.inventory.new(actor, self.department)
        job = await self.inventory.job(identity, actor)
        await self.inventory.add_file(job, suffix + '.json', json.dumps({'app_id': 5, 'app_hash': 'saved', 'device': 'Original device', 'twoFA': 'secret-test'}).encode())
        await self.inventory.add_file(job, suffix + '.session', self.session_bytes(suffix))
        return job

    async def test_upload_json_before_session_and_restart(self):
        job = await self.upload()
        reopened = await self.inventory.job(job['id'], 1)
        item = reopened['payload']['sessions'][0]
        self.assertEqual(item['metadata']['app_id'], 5)
        self.assertEqual(item['metadata']['device'], 'Original device')
        self.assertEqual(item['metadata']['twoFA'], 'secret-test')
        self.assertEqual(Path(item['path']).read_bytes(), self.session_bytes('comparison'))
        self.assertIsNone(await self.inventory.job(job['id'], 2))
        denied = await self.ui.handle('admin:import:' + job['id'], 2, False)
        self.assertIn('Нет доступа', denied.text)

    async def test_missing_json_never_connects(self):
        identity = await self.inventory.new(1, self.department)
        job = await self.inventory.job(identity, 1)
        await self.inventory.add_file(job, 'alone.session', self.session_bytes())
        with patch.object(self.inventory.manager, 'verify_session_file_alive', AsyncMock()) as verify:
            with self.assertRaises(CatalogError):
                await self.inventory.run(job)
        verify.assert_not_awaited()

    async def test_real_probe_uses_only_original_read_requests_and_closes(self):
        job = await self.upload()
        item = job['payload']['sessions'][0]
        client = Mock()
        client.connect = AsyncMock()
        client.disconnect = AsyncMock()
        client.is_connected.return_value = True
        client.get_me = AsyncMock(return_value=SimpleNamespace(id=42, phone='15550000000', username='user', first_name='Name'))
        client.__call__ = AsyncMock(return_value=SimpleNamespace(config={}))
        class FakeClient:
            def __getattr__(self, name):
                return getattr(client, name)
            async def __call__(self, request):
                return await client.__call__(request)
        def build(*args, **kwargs):
            wrapped = FakeClient()
            wrapped._shop_metadata_identity = {}
            return track_client(wrapped)
        with patch.object(self.inventory.manager, '_build_client', side_effect=build):
            result = await self.inventory.run(job)
        self.assertEqual(result['success'], 1)
        client.connect.assert_awaited_once()
        client.get_me.assert_awaited_once()
        client.disconnect.assert_awaited_once()
        client.session.close.assert_called_once()
        self.assertEqual(type(client.__call__.call_args.args[0]).__name__, 'GetAppConfigRequest')
        self.assertEqual((await self.db.department(self.department))['stock'], 1)

    async def test_client_profile_and_proxy_match_json(self):
        job = await self.upload()
        item = job['payload']['sessions'][0]
        factory = Mock()
        proxy = {'type': 'socks5', 'host': '127.0.0.1', 'port': 1080, 'username': 'user', 'password': 'pass'}
        self.inventory.manager._build_client(Path(item['path']), proxy, item['metadata'], client_factory=factory, read_only=True)
        options = factory.call_args.kwargs
        self.assertEqual(options['api_id'], 5)
        self.assertEqual(options['api_hash'], 'saved')
        self.assertEqual(options['device_model'], 'Original device')
        self.assertFalse(options['receive_updates'])
        self.assertFalse(options['auto_reconnect'])
        self.assertEqual(options['request_retries'], 0)
        self.assertEqual(options['connection_retries'], 0)
        self.assertEqual(options['proxy']['addr'], '127.0.0.1')
        self.assertEqual(options['proxy']['username'], 'user')
        strict = Inventory(self.db, replace(self.settings, require_proxy_for_login=True))
        with self.assertRaises(RuntimeError):
            strict.manager._build_client(Path(item['path']), None, item['metadata'], client_factory=factory)

    async def test_duplicate_replace_and_repeat_import_buttons(self):
        alive = outcome('authorized', user_id=42, phone='15550000000', username='', first_name='Name')
        first = await self.upload('first')
        with patch.object(self.inventory.manager, 'verify_session_file_alive', AsyncMock(return_value=alive)):
            await self.inventory.run(first)
            second = await self.upload('second')
            result = await self.inventory.run(second)
            self.assertTrue(result['duplicates'])
            screen = await self.ui.job_screen(second)
            actions = [b.action for row in screen.rows for b in row]
            self.assertIn(f"admin:import_run:{second['id']}:replace", actions)
            second['mode'] = 'replace'
            result = await self.inventory.run(second)
            self.assertEqual(result['success'], 1)
            self.assertEqual((await self.db.department(self.department))['stock'], 1)
            third = await self.upload('third')
            third['mode'] = 'duplicates'
            await self.inventory.run(third)
        self.assertEqual((await self.db.department(self.department))['stock'], 2)
        with self.db.connection() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM accounts WHERE status='removed'").fetchone()[0], 1)

    async def test_replacement_does_not_touch_sold_account_or_failed_check(self):
        alive = outcome('authorized', user_id=42, phone='15550000000')
        first = await self.upload('first')
        with patch.object(self.inventory.manager, 'verify_session_file_alive', AsyncMock(return_value=alive)):
            await self.inventory.run(first)
        second = await self.upload('second')
        second['mode'] = 'replace'
        with patch.object(self.inventory.manager, 'verify_session_file_alive', AsyncMock(return_value=outcome('temporary_error', 'CONNECTION_FAILED', 'Timeout'))):
            await self.inventory.run(second)
        self.assertEqual((await self.db.department(self.department))['stock'], 1)
        with self.db.connection() as db:
            db.execute("UPDATE accounts SET status='sold',sold_to=50 WHERE status='available'")
        with patch.object(self.inventory.manager, 'verify_session_file_alive', AsyncMock(return_value=alive)):
            result = await self.inventory.run(second)
        self.assertEqual(result['success'], 0)
        self.assertIn('продан', result['errors'][0])

    async def test_three_connection_attempts_and_flood_backoff(self):
        job = await self.upload()
        client = Mock()
        client.connect = AsyncMock(side_effect=TimeoutError())
        client.disconnect = AsyncMock()
        with patch.object(self.inventory.manager, '_build_client', return_value=client) as build, \
             patch('shopbot.legacy_accounts.session_flow.asyncio.sleep', AsyncMock()):
            with self.assertRaises(TimeoutError):
                await self.inventory.manager._connect_probe_client(Path(job['payload']['sessions'][0]['path']), None, {})
        self.assertEqual(build.call_count, 3)
        client.disconnect.assert_awaited()
        with patch.object(self.inventory.manager, '_probe_session_file', AsyncMock(side_effect=FloodWaitError(request=None, capture=60))) as probe:
            item = job['payload']['sessions'][0]
            result = await self.inventory.manager.verify_session_file_alive(item['path'], item['metadata'])
            self.assertEqual(result['error_code'], 'FLOOD_WAIT')
            from shopbot.legacy_accounts.session_handoff import authorization_id
            identity = authorization_id(item['path'])
            self.assertIsNotNone(identity)
            self.assertIsNotNone(await check_store.session_retry(identity), str(result))
            result = await self.inventory.manager.verify_session_file_alive(item['path'], item['metadata'])
            self.assertEqual(result['check_state'], 'temporary_error')
            probe.assert_awaited_once()

    async def test_country_proxy_wins_global_and_survives_restart(self):
        job = await self.upload()
        country_proxy = {'type': 'socks5', 'host': '192.0.2.1', 'port': 1080}
        proxy_store.save_global_proxy({'type': 'socks5', 'host': '192.0.2.2', 'port': 1080})
        with self.db.connection() as db:
            db.execute('UPDATE countries SET proxy_json=? WHERE id=?', (json.dumps(country_proxy), self.country))
        with patch.object(self.inventory.manager, 'verify_session_file_alive', AsyncMock(return_value=outcome('temporary_error'))) as verify:
            await self.inventory.run(job)
        self.assertEqual(verify.call_args.args[2], country_proxy)
        self.assertEqual(proxy_store.load_global_proxy()['host'], '192.0.2.2')

    async def test_phone_login_uses_original_flow_and_adds_stock(self):
        from shopbot.legacy_accounts.session_flow import LOGIN_STEP_TIMEOUT
        source = self.session_bytes('phone')
        profile = SimpleNamespace(id=71, phone='15550000071', username='phone', first_name='Name')
        clients = []
        class Client:
            def __init__(self, path):
                path = Path(str(path) if str(path).endswith('.session') else str(path) + '.session')
                path.parent.mkdir(parents=True, exist_ok=True)
                if not path.exists():
                    path.write_bytes(source)
                self.session = SQLiteSession(str(path))
                self.connect = AsyncMock()
                self.disconnect = AsyncMock()
                self.send_code_request = AsyncMock(return_value=SimpleNamespace(phone_code_hash='test-hash'))
                self.sign_in = AsyncMock()
                self.get_me = AsyncMock(return_value=profile)
                self._shop_metadata_identity = {}
                clients.append(self)
            def is_connected(self):
                return True
            async def __call__(self, request):
                return SimpleNamespace(config={})
        def build(path, *args, **kwargs):
            return track_client(Client(path))
        await self.ui.handle(f'admin:phone_new:{self.department}', 1, True)
        message = SimpleNamespace(from_user=SimpleNamespace(id=1), text='+15550000071')
        with patch.object(self.inventory.manager, '_build_client', side_effect=build):
            await self.ui.message(message, True)
            self.assertEqual((await self.inventory.active(1))['stage'], 'code')
            message.text = '12345'
            screen = await self.ui.message(message, True)
        self.assertIn('Всего добавлено из загрузки: <b>1</b>', screen.text)
        clients[0].send_code_request.assert_awaited_once_with('+15550000071')
        clients[0].sign_in.assert_awaited_once_with(phone='+15550000071', code='12345', phone_code_hash='test-hash')
        self.assertEqual((await self.db.department(self.department))['stock'], 1)
        self.assertFalse(self.inventory.manager.active)

    async def test_interrupted_commit_is_not_imported_twice(self):
        job = await self.upload('once')
        item = job['payload']['sessions'][0]
        result = outcome('authorized', user_id=42, phone='15550000000')
        identity = await self.inventory.accept(job, item, result)
        job['stage'] = 'checking'
        await self.inventory.save(job)
        await self.inventory.recover()
        restored = await self.inventory.job(job['id'], 1)
        self.assertEqual(restored['stage'], 'result')
        with patch.object(self.inventory.manager, 'verify_session_file_alive', AsyncMock()) as verify:
            await self.inventory.run(restored)
        verify.assert_not_awaited()
        self.assertEqual(restored['payload']['sessions'][0]['created_id'], identity)
        self.assertEqual((await self.db.department(self.department))['stock'], 1)


if __name__ == '__main__':
    unittest.main()
