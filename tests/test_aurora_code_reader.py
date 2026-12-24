from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from telethon.crypto import AuthKey
from telethon.errors import FloodWaitError
from telethon.sessions import SQLiteSession

from shopbot.account_metadata import normalize_account_metadata
from shopbot.config import Settings
from shopbot.session_flow import ShopSessionManager
from shopbot import db
from shopbot.session_handoff import mark_handed_off


class AuroraCodeReaderTests(unittest.IsolatedAsyncioTestCase):
    async def test_downloaded_authorization_still_allows_reading_login_code(self):
        with patch.object(db, 'DB_PATH', Path(self.tmp.name) / 'shop.db'):
            await db.init_db()
            await mark_handed_off(self.path)
            with patch.object(self.manager, '_get_product_session_path', AsyncMock(return_value=str(self.path))), \
                 patch.object(self.manager, '_load_product_proxy', AsyncMock(return_value=self.route)), \
                 patch('shopbot.proxy_utils.TelegramClient', side_effect=self.factory):
                self.assertEqual(await self.manager.fetch_code_from_telegram(1), '12345')
        self.assertEqual(self.events, ['connect', ('get_messages', 777000, 30), 'disconnect'])

    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'account.session'
        session = SQLiteSession(str(self.path))
        session.set_dc(2, '203.0.113.10', 443)
        session.auth_key = AuthKey(bytes(range(256)))
        session.save()
        session.close()
        self.path.with_suffix('.json').write_text('{"app_id":5,"app_hash":"test","device":"Source PC"}')
        self.manager = ShopSessionManager(Settings(bot_token='test', admin_ids={1}, api_id=1, api_hash='config'))
        self.events = []
        self.created = []
        self.route = {'type': 'socks5', 'host': '127.0.0.1', 'port': 1080}

    def factory(self, *args, **kwargs):
        self.created.append(kwargs)
        events = self.events
        async def connect():
            events.append('connect')
        async def history(sender, *, limit):
            events.append(('get_messages', sender, limit))
            return [SimpleNamespace(raw_text='Login code: 12345', date=datetime.now(timezone.utc) - timedelta(days=1))]
        async def disconnect():
            events.append('disconnect')
        return SimpleNamespace(connect=AsyncMock(side_effect=connect), is_connected=lambda: True,
                               get_messages=AsyncMock(side_effect=history),
                               get_me=AsyncMock(side_effect=AssertionError('Unexpected profile request')),
                               get_entity=AsyncMock(side_effect=AssertionError('Unexpected entity request')),
                               is_user_authorized=AsyncMock(side_effect=AssertionError('Unexpected auth request')),
                               disconnect=AsyncMock(side_effect=disconnect), session=SimpleNamespace(close=Mock()))

    async def read(self, factory=None):
        with patch.object(self.manager, '_get_product_session_path', AsyncMock(return_value=str(self.path))), \
             patch.object(self.manager, '_load_product_proxy', AsyncMock(return_value=self.route)), \
             patch('shopbot.session_handoff.ensure_server_access', AsyncMock()), \
             patch('shopbot.proxy_utils.TelegramClient', side_effect=factory or self.factory):
            return await self.manager.fetch_code_from_telegram(1)

    async def test_exact_aurora_public_method_sequence_and_connection_options(self):
        self.assertEqual(await self.read(), '12345')
        self.assertEqual(self.events, ['connect', ('get_messages', 777000, 30), 'disconnect'])
        self.assertEqual(len(self.created), 1)
        options = self.created[0]
        for field, expected in dict(receive_updates=False, connection_retries=0, request_retries=0,
                                    retry_delay=5, timeout=20, flood_sleep_threshold=0,
                                    auto_reconnect=False, api_id=5, device_model='Source PC').items():
            self.assertEqual(options[field], expected, field)

    async def test_connect_retry_closes_old_client_before_wait_and_uses_same_proxy(self):
        attempts = []
        def factory(*args, **kwargs):
            client = self.factory(*args, **kwargs)
            attempts.append(client)
            if len(attempts) == 1:
                client.connect.side_effect = OSError('test transport failure')
            return client
        async def sleep(seconds):
            self.assertEqual(seconds, 5)
            attempts[0].session.close.assert_called_once()
        with patch('shopbot.session_flow.asyncio.sleep', AsyncMock(side_effect=sleep)):
            self.assertEqual(await self.read(factory), '12345')
        self.assertEqual(len(attempts), 2)
        self.assertEqual(self.created[0]['proxy'], self.created[1]['proxy'])
        attempts[0].get_messages.assert_not_awaited()

    async def test_flood_wait_from_history_does_not_reconnect_or_retry(self):
        def factory(*args, **kwargs):
            client = self.factory(*args, **kwargs)
            client.get_messages.side_effect = FloodWaitError(request=None, capture=60)
            return client
        with self.assertRaises(FloodWaitError):
            await self.read(factory)
        self.assertEqual(len(self.created), 1)
        self.assertEqual(self.events, ['connect', 'disconnect'])

    async def test_optional_import_defaults_match_aurora_without_replacing_explicit_values(self):
        settings = self.manager.settings
        missing = normalize_account_metadata({}, 'account.session', settings=settings)
        self.assertEqual([missing[k] for k in ('device', 'sdk', 'app_version', 'lang_code', 'system_lang_code')],
                         ['Desktop', 'Windows 11', '7.4.7', 'en', 'en-US'])
        supplied = normalize_account_metadata({'device':'Original', 'SDK':'Original OS'}, 'account.session', settings=settings)
        self.assertEqual((supplied['device'], supplied['sdk']), ('Original', 'Original OS'))

    async def test_validation_freeze_probe_uses_only_get_app_config(self):
        client = AsyncMock(return_value=SimpleNamespace(config={}))
        result = await self.manager._inspect_account_security(client)
        self.assertFalse(result['frozen'])
        self.assertIsNone(result['twofa_enabled'])
        self.assertEqual(client.await_count, 1)
        request = client.call_args.args[0]
        self.assertEqual(type(request).__name__, 'GetAppConfigRequest')
        self.assertEqual(request.hash, 0)

    async def test_validation_flood_wait_is_not_hidden_by_other_probes(self):
        client = AsyncMock(side_effect=FloodWaitError(request=None, capture=60))
        with self.assertRaises(FloodWaitError):
            await self.manager._inspect_account_security(client)
        client.assert_awaited_once()
