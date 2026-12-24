"""Exercise the real shop flow against synthetic storage, with Telegram I/O replaced."""
from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from telethon.crypto import AuthKey
from telethon.sessions import SQLiteSession

from shopbot import app, db
from shopbot.config import Settings
from shopbot.session_flow import ShopSessionManager


class ImportPurchaseFlowTests(unittest.IsolatedAsyncioTestCase):
    async def test_import_purchase_and_code_preserve_parameters_without_rechecking_or_leaking_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            patcher = patch.object(db, 'DB_PATH', root / 'shop.db')
            patcher.start()
            self.addCleanup(patcher.stop)
            await db.init_db()
            path = root / 'source.session'
            session = SQLiteSession(str(path))
            session.set_dc(2, '203.0.113.10', 443)
            session.auth_key = AuthKey(bytes(range(256)))
            session.save()
            session.close()
            raw = dict(app_id=456, app_hash='imported-test-hash', device='Saved PC',
                       SDK='Saved OS', app_version='9.0', phone='1234567890', user_id=321)
            data = dict(session_path=str(path), upload_sessions=[dict(path=str(path), metadata=raw,
                        original_json=json.dumps(raw))], title='Test', country='USA', price=10)
            state = SimpleNamespace(get_data=AsyncMock(return_value=data), clear=AsyncMock(),
                                    update_data=AsyncMock())
            settings = Settings(bot_token='test', admin_ids={1}, api_id=1, api_hash='config-test-hash')
            manager = ShopSessionManager(settings)
            route = dict(type='socks5', host='127.0.0.1', port=1080)
            constructed, clients = [], []

            async def messages(*args, **kwargs):
                yield SimpleNamespace(date=datetime.now(timezone.utc), raw_text='Login code: 67890')

            def factory(*args, **kwargs):
                constructed.append(kwargs)
                client = SimpleNamespace(get_me=AsyncMock(return_value=SimpleNamespace(
                    id=321, phone='1234567890', username='tester', first_name='Test')),
                    get_entity=AsyncMock(return_value=777000), iter_messages=messages,
                    get_messages=AsyncMock(return_value=[SimpleNamespace(raw_text='Login code: 67890')]),
                    disconnect=AsyncMock(), session=SimpleNamespace(close=Mock()))
                clients.append(client)
                return client

            with patch.object(app, 'settings', settings), patch.object(app, 'session_manager', manager), \
                 patch.object(manager, '_load_login_proxy', return_value=route), \
                 patch.object(manager, '_connect_with_backoff', AsyncMock()) as connect, \
                 patch.object(manager, '_inspect_account_security', AsyncMock(return_value={'frozen': False, 'twofa_enabled': False})), \
                 patch('shopbot.proxy_utils.TelegramClient', side_effect=factory), \
                 patch.object(app.bot, 'send_message', AsyncMock()) as log_send, \
                 patch.object(app, 'ensure_known_user', AsyncMock()):
                await app.finish_admin_add_products(SimpleNamespace(answer=AsyncMock()), state, 1)
                products = await db.list_products(country='USA')
                self.assertEqual(len(products), 1)
                product = products[0]
                self.assertEqual(connect.await_count, 1)
                self.assertEqual(await app.verify_product_alive_for_sale(product, context='test'), 'alive')
                self.assertEqual(connect.await_count, 1, 'Fresh import must not open another connection at checkout')

                await db.upsert_user(10, 'buyer', 'Buyer')
                await db.add_balance(10, 100, 'topup', 'test')
                self.assertTrue((await db.purchase_product(10, product['product_id'])).ok)
                status = SimpleNamespace(edit_text=AsyncMock())
                query = SimpleNamespace(data=f"request_code:{product['product_id']}",
                                        from_user=SimpleNamespace(id=10), answer=AsyncMock(),
                                        message=SimpleNamespace(edit_text=AsyncMock(return_value=status)))
                await app.request_code(query)
                self.assertEqual(connect.await_count, 2, 'Code retrieval should be the second connection')
                self.assertIn('67890', status.edit_text.call_args.args[0])
                self.assertNotRegex(str(log_send.call_args_list), r'(?<!\d)67890(?!\d)')
                self.assertEqual(await db.get_balance(10), 90)
                self.assertEqual((await db.get_product(product['product_id']))['status'], 'sold')

            self.assertEqual(len(constructed), 2)
            clients[0].get_me.assert_awaited_once()
            clients[1].get_me.assert_not_awaited()
            clients[1].get_entity.assert_not_awaited()
            clients[1].get_messages.assert_awaited_once_with(777000, limit=30)
            for kwargs in constructed:
                self.assertEqual(kwargs['api_id'], 456)
                self.assertEqual(kwargs['api_hash'], 'imported-test-hash')
                self.assertEqual(kwargs['device_model'], 'Saved PC')
                self.assertEqual(kwargs['system_version'], 'Saved OS')
                self.assertEqual(kwargs['proxy']['addr'], '127.0.0.1')
                self.assertFalse(kwargs['receive_updates'])
            for client in clients:
                client.session.close.assert_called_once()
