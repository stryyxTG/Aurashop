import importlib.util
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from shopbot import app
from shopbot.account_metadata import normalize_account_metadata
from shopbot.config import Settings


class DiagnosticsTests(unittest.IsolatedAsyncioTestCase):
    async def test_login_code_never_enters_log_channel(self):
        send = AsyncMock()
        with patch.object(app, 'get_user', AsyncMock(return_value=None)), \
             patch.object(app.bot, 'send_message', send):
            await app.log_purchase('code_sent', user_id=1, product_id=2, code='987654')
        self.assertNotIn('987654', str(send.call_args))
        self.assertIn('не журналируется', send.call_args.args[1])

    async def test_uppercase_sdk_is_preserved_like_aurora(self):
        settings = Settings(bot_token='test', admin_ids={1}, api_id=1, api_hash='test')
        metadata = normalize_account_metadata({'SDK': 'Source OS'}, 'a.session', settings=settings)
        self.assertEqual(metadata['sdk'], 'Source OS')

    async def test_offline_diagnostic_does_not_connect_or_expose_secrets(self):
        path = Path(__file__).resolve().parents[1] / 'scripts/inspect_account_connection.py'
        spec = importlib.util.spec_from_file_location('connection_diagnostics', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'data').mkdir()
            session = root / 'account.session'
            session.write_bytes(b'not opened by diagnostics')
            session.with_suffix('.json').write_text(json.dumps({'app_id': 5, 'app_hash': 'sensitive-api-hash',
                                                               'device': 'Saved device', 'SDK': 'Source OS'}), encoding='utf-8')
            conn = sqlite3.connect(root / 'data/shop.db')
            try:
                conn.executescript('''CREATE TABLE products(product_id INTEGER, session_path TEXT, country TEXT);
                    CREATE TABLE catalog_countries(name TEXT, is_active INTEGER, proxy_settings_json TEXT);''')
                conn.execute('INSERT INTO products VALUES (1, ?, ?)', (str(session), 'USA'))
                conn.execute('INSERT INTO catalog_countries VALUES (?, 1, ?)', ('USA', json.dumps({
                    'type': 'socks5', 'host': 'private-proxy.example', 'port': 1080,
                    'username': 'private-user', 'password': 'private-password'})))
                conn.commit()
            finally:
                conn.close()
            with patch.object(module, 'ROOT', root), \
                 patch.object(module, 'load_settings', return_value=Settings(bot_token='test', admin_ids={1}, api_id=1, api_hash='test')), \
                 patch('shopbot.proxy_utils.TelegramClient') as client:
                result = module.inspect_product(1)
            client.assert_not_called()
            rendered = json.dumps(result)
            for secret in ('sensitive-api-hash', 'private-proxy.example', 'private-user', 'private-password'):
                self.assertNotIn(secret, rendered)
            self.assertEqual(result['route']['source'], 'country')
            self.assertEqual(result['connection_parameters']['sdk'], 'Source OS')
            self.assertNotIn('sdk', result['fields_using_config_defaults'])
