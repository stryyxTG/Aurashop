from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from shopbot import app, check_store, db
from shopbot.check_results import outcome


class InventoryReplacementTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        patcher = patch.object(db, 'DB_PATH', Path(self.tmp.name) / 'shop.db')
        patcher.start()
        self.addCleanup(patcher.stop)
        await db.init_db()

    async def create(self, **overrides):
        values = dict(title='Old', country='USA', price=2, description='old description', extra_code='',
                      session_path='old.session', phone='+1 (234) 567-8901', telegram_id=101,
                      username='', first_name='', twofa_password='', created_by=1)
        values.update(overrides)
        return await db.create_product(**values)

    async def test_replace_all_matching_stock_and_remove_old_cart_entries(self):
        old = await self.create()
        second = await self.create(session_path='copy.session')
        await db.add_product_to_cart(7, old)
        new = await self.create(title='New', price=3, phone='12345678901', telegram_id=202,
                                session_path='new.session', replace_existing=True)
        self.assertEqual((await db.get_product(old))['status'], 'removed')
        self.assertEqual((await db.get_product(second))['status'], 'removed')
        row = await db.get_product(new)
        self.assertEqual((row['status'], row['session_path'], row['title'], row['price']),
                         ('available', 'new.session', 'New', 3))
        async with db.get_db_conn() as conn:
            async with conn.execute('SELECT COUNT(*) FROM cart_items') as cursor:
                self.assertEqual((await cursor.fetchone())[0], 0)

    async def test_failed_new_insert_rolls_back_retirement(self):
        old = await self.create()
        with self.assertRaises(Exception):
            await self.create(title=None, session_path='new.session', replace_existing=True)
        self.assertEqual((await db.get_product(old))['status'], 'available')
        self.assertEqual(await db.count_products(), 1)

    async def test_busy_check_blocks_replacement(self):
        old = await self.create()
        await check_store.acquire_check(old)
        with self.assertRaisesRegex(ValueError, 'проверяется'):
            await self.create(session_path='new.session', replace_existing=True)
        self.assertEqual((await db.get_product(old))['status'], 'available')

    async def test_sold_match_blocks_entire_replacement(self):
        available = await self.create()
        sold = await self.create(session_path='sold.session')
        await db.claim_product_for_admin(1, sold)
        with self.assertRaisesRegex(ValueError, 'продан или занят'):
            await self.create(session_path='new.session', replace_existing=True)
        self.assertEqual((await db.get_product(available))['status'], 'available')
        self.assertEqual((await db.get_product(sold))['status'], 'sold')

    async def test_default_duplicate_creation_does_not_retire_stock(self):
        old = await self.create()
        await self.create(session_path='new.session')
        self.assertEqual((await db.get_product(old))['status'], 'available')

    async def test_only_one_active_replacement_after_consecutive_requests(self):
        await self.create()
        first = await self.create(session_path='first.session', replace_existing=True)
        second = await self.create(session_path='second.session', replace_existing=True)
        self.assertEqual((await db.get_product(first))['status'], 'removed')
        self.assertEqual((await db.get_product(second))['status'], 'available')
        self.assertEqual(await db.count_products(), 1)

    async def test_replace_callback_preserves_upload_and_sets_explicit_mode(self):
        state = SimpleNamespace(
            get_state=AsyncMock(return_value=app.AdminAddProductStates.waiting_extra_code.state),
            get_data=AsyncMock(return_value={'title': 'USA', 'bulk_sessions': ['new.session']}),
            update_data=AsyncMock())
        query = SimpleNamespace(from_user=SimpleNamespace(id=1), answer=AsyncMock(), message=object())
        self.assertTrue(app.ActiveFlowGuardMiddleware()._is_allowed_callback(
            app.AdminAddProductStates.waiting_extra_code.state, 'admin_replace_import'))
        with patch.object(app, 'is_admin', return_value=True), \
             patch.object(app, 'finish_admin_add_products', AsyncMock()) as finish:
            await app.admin_replace_import(query, state)
        state.update_data.assert_awaited_once_with(replace_existing_accounts=True, allow_duplicate_accounts=False)
        finish.assert_awaited_once_with(query.message, state, 1)

    async def test_single_upload_offers_replacement_then_retires_old_only_after_confirmation(self):
        old = await self.create()
        data = dict(title='New', country='USA', price=3, session_path='new.session')
        state = SimpleNamespace(get_data=AsyncMock(side_effect=lambda: dict(data)),
                                update_data=AsyncMock(), clear=AsyncMock())
        message = SimpleNamespace(answer=AsyncMock(), answer_document=AsyncMock())
        manager = SimpleNamespace(verify_session_file_alive=AsyncMock(return_value=outcome(
            'authorized', user_id=101, phone='12345678901', username='', first_name='User')),
            cleanup=AsyncMock())
        with patch.object(app, 'session_manager', manager), \
             patch.object(app, 'save_account_metadata', return_value={}):
            await app.finish_admin_add_products(message, state, 1)
            self.assertEqual((await db.get_product(old))['status'], 'available')
            keyboard = message.answer.await_args.kwargs['reply_markup']
            callbacks = [b.callback_data for row in keyboard.inline_keyboard for b in row]
            self.assertIn('admin_replace_import', callbacks)
            data['replace_existing_accounts'] = True
            await app.finish_admin_add_products(message, state, 1)
        self.assertEqual((await db.get_product(old))['status'], 'removed')
        self.assertEqual(await db.count_products(), 1)

    async def test_failed_upload_validation_leaves_old_stock_untouched(self):
        old = await self.create()
        state = SimpleNamespace(get_data=AsyncMock(return_value=dict(
            title='New', country='USA', price=3, session_path='new.session', replace_existing_accounts=True)))
        message = SimpleNamespace(answer=AsyncMock())
        manager = SimpleNamespace(verify_session_file_alive=AsyncMock(return_value=outcome(
            'temporary_error', 'CONNECTION_FAILED', 'Connection failed')))
        with patch.object(app, 'session_manager', manager):
            await app.finish_admin_add_products(message, state, 1)
        self.assertEqual((await db.get_product(old))['status'], 'available')

    async def test_bulk_replacement_skips_accounts_created_in_first_pass(self):
        old = await self.create()
        data = dict(title='New', country='USA', price=3,
                    bulk_sessions=['new.session', 'unrelated.session'])

        async def update(**values):
            data.update(values)

        async def verify(path, *_):
            user_id, phone = (101, '12345678901') if path == 'new.session' else (303, '55555555555')
            return outcome('authorized', user_id=user_id, phone=phone, username='', first_name='User')

        state = SimpleNamespace(get_data=AsyncMock(side_effect=lambda: dict(data)),
                                update_data=AsyncMock(side_effect=update), clear=AsyncMock())
        message = SimpleNamespace(answer=AsyncMock(), answer_document=AsyncMock())
        manager = SimpleNamespace(verify_session_file_alive=AsyncMock(side_effect=verify), cleanup=AsyncMock())
        with patch.object(app, 'session_manager', manager), \
             patch.object(app, 'save_account_metadata', return_value={}):
            await app.finish_admin_add_products(message, state, 1)
            self.assertEqual((await db.get_product(old))['status'], 'available')
            self.assertEqual(data['created_upload_paths'], ['unrelated.session'])
            data['replace_existing_accounts'] = True
            await app.finish_admin_add_products(message, state, 1)
        self.assertEqual((await db.get_product(old))['status'], 'removed')
        self.assertEqual(await db.count_products(), 2)
        self.assertEqual(manager.verify_session_file_alive.await_count, 3)

    async def test_mixed_duplicates_and_connection_failures_offer_all_actions(self):
        await self.create()
        duplicate = Path(self.tmp.name) / 'duplicate.session'
        pending = Path(self.tmp.name) / 'pending.session'
        duplicate.touch()
        pending.touch()
        data = dict(title='New', country='USA', price=3, bulk_sessions=[str(duplicate), str(pending)])

        async def verify(path, *_):
            if path == str(pending):
                return outcome('temporary_error', 'CONNECTION_FAILED', 'Connection failed')
            return outcome('authorized', user_id=101, phone='12345678901')

        state = SimpleNamespace(get_data=AsyncMock(return_value=data), update_data=AsyncMock(), clear=AsyncMock())
        message = SimpleNamespace(answer=AsyncMock(), answer_document=AsyncMock())
        manager = SimpleNamespace(verify_session_file_alive=AsyncMock(side_effect=verify))
        with patch.object(app, 'session_manager', manager):
            await app.finish_admin_add_products(message, state, 1)
        keyboard = message.answer.await_args.kwargs['reply_markup']
        callbacks = [button.callback_data for row in keyboard.inline_keyboard for button in row]
        for action in ('admin_retry_import', 'admin_replace_import', 'admin_add_force_duplicates'):
            self.assertIn(action, callbacks)
        state.clear.assert_not_awaited()
