import asyncio
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock

from aiogram import Bot, Dispatcher
from aiogram.types import Chat, Message, MessageEntity, Update, User, CallbackQuery

from shopbot.bot import create_router
from shopbot.catalog import Catalog, CatalogError, price
from shopbot.catalog_ui import CatalogUI
from shopbot.config import Settings
from shopbot.rich_text import description_block, description_from_message


class CatalogTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        root = Path(__file__).resolve().parents[1] / '.preview'
        root.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=root)
        self.path = Path(self.temp.name) / 'catalog.sqlite3'
        self.db = Catalog(self.path)
        await self.db.initialize()
        self.ui = CatalogUI(self.db)

    async def asyncTearDown(self):
        self.temp.cleanup()

    async def seed(self):
        country = await self.db.create_country('США', 10)
        department = await self.db.create_department(country, 'Стандарт', '0,014', '', 10)
        return country, department

    async def test_empty_database_and_restart(self):
        self.assertEqual(await self.db.countries(), [])
        country, department = await self.seed()
        await self.db.set_draft(10, 'department_price', {'country': country, 'name': 'Новый'})
        reopened = Catalog(self.path)
        await reopened.initialize()
        self.assertEqual((await reopened.department(department))['price'], '0.014')
        self.assertEqual((await reopened.draft(10))[1]['name'], 'Новый')
        self.assertEqual((await reopened.country(country))['stock'], 0)

    async def test_hidden_items_and_direct_callbacks(self):
        country, department = await self.seed()
        await self.db.update('department', department, 'visible', 0, 10)
        self.assertIsNone(await self.db.department(department))
        self.assertIn('недоступен', (await self.ui.handle(f'product:{department}', 20, False)).text)
        await self.db.update('department', department, 'visible', 1, 10)
        await self.db.update('country', country, 'visible', 0, 10)
        self.assertEqual(await self.db.countries(), [])
        self.assertEqual(await self.db.departments(country), [])
        self.assertIsNone(await self.db.department(department))
        self.assertIsNotNone(await self.db.department(department, False))

    async def test_stock_counts_only_available_and_visible(self):
        country, department = await self.seed()
        hidden = await self.db.create_department(country, 'Другой', '2', '', 10)
        with self.db.connection() as db:
            db.executemany('INSERT INTO accounts(department_id,status) VALUES(?,?)',
                           [(department, 'available'), (department, 'sold'),
                            (department, 'reserved'), (department, 'removed'), (hidden, 'available')])
        self.assertEqual((await self.db.country(country))['stock'], 2)
        await self.db.update('department', hidden, 'visible', 0, 10)
        self.assertEqual((await self.db.country(country))['stock'], 1)
        self.assertEqual((await self.db.department(department))['stock'], 1)

    async def test_duplicates_hidden_and_concurrent(self):
        country, department = await self.seed()
        await self.db.update('country', country, 'visible', 0, 10)
        with self.assertRaises(CatalogError):
            await self.db.create_country('  сша ', 10)
        with self.assertRaises(CatalogError):
            await self.db.create_department(country, 'СТАНДАРТ', '2', '', 10)
        other = await self.db.create_country('Канада', 10)
        await self.db.create_department(other, 'Стандарт', '2', '', 10)
        results = await asyncio.gather(self.db.create_country('Германия', 10),
                                       self.db.create_country('Германия', 11), return_exceptions=True)
        self.assertEqual(sum(isinstance(result, CatalogError) for result in results), 1)

    async def test_admin_permissions(self):
        country, department = await self.seed()
        for action in ('admin:country_new', f'admin:toggle:country:{country}',
                       f'admin:edit:department:{department}:price', 'manage:products'):
            self.assertIn('Нет доступа', (await self.ui.handle(action, 20, False)).text)
        await self.ui.handle('admin:country_new', 10, True)
        await self.ui.submit(10, False, 'Нельзя', '')
        self.assertIsNotNone(await self.db.draft(10))
        self.assertIsNone(await self.db.draft(20))
        self.assertEqual(len(await self.db.countries(False)), 1)
        self.assertEqual((await self.db.country(country))['visible'], 1)

    async def test_form_validation_resume_edit_and_cancel(self):
        country = await self.db.create_country('США', 10)
        await self.ui.handle(f'admin:department_new:{country}', 10, True)
        await self.ui.submit(10, True, 'Базовый', '')
        response = await self.ui.submit(10, True, 'NaN', '')
        self.assertTrue(response.input_hint)
        self.assertEqual((await self.db.draft(10))[0], 'department_price')
        resumed = CatalogUI(Catalog(self.path))
        await resumed.submit(10, True, '0,0140', '')
        await resumed.submit(10, True, 'Описание', '<b>Описание</b>')
        row = (await self.db.departments(country))[0]
        self.assertEqual(row['price'], '0.014')
        self.assertEqual(row['description'], '<b>Описание</b>')
        self.assertIsNone(await self.db.draft(10))
        await self.ui.handle(f"admin:edit:department:{row['id']}:description", 10, True)
        await self.ui.submit(10, True, '-', '')
        self.assertEqual((await self.db.department(row['id']))['description'], '')
        await self.ui.handle('admin:country_new', 10, True)
        await self.ui.handle('admin:countries:0', 10, True)
        self.assertIsNone(await self.db.draft(10))

    async def test_pagination_and_malformed_callbacks(self):
        for index in range(10):
            await self.db.create_country(f'Страна {index}', 10)
        page = await self.ui.handle('buy:1', 20, False)
        countries = [b for row in page.rows for b in row if b.action.startswith('country:')]
        self.assertEqual(len(countries), 2)
        for action in ('product:bad', 'country', 'admin:edit', 'admin:toggle:unknown:1'):
            self.assertIsNotNone(await self.ui.handle(action, 10, True))

    async def test_real_router_admin_input_and_callback_denial(self):
        settings = Settings('Shop', '', frozenset({10}), '', 8088, self.path)
        dispatcher = Dispatcher()
        dispatcher.include_router(create_router(settings, self.db))
        bot = Bot('123456:' + 'x' * 35)
        bot.session = AsyncMock(return_value=True)
        now = datetime.now(timezone.utc)
        def callback(actor, action, update_id):
            user = User(id=actor, is_bot=False, first_name='User')
            message = Message(message_id=1, date=now, chat=Chat(id=actor, type='private'))
            return Update(update_id=update_id, callback_query=CallbackQuery(
                id=str(update_id), from_user=user, message=message,
                chat_instance='local', data='ui:' + action))
        await dispatcher.feed_update(bot, callback(20, 'admin:country_new', 1))
        self.assertIsNone(await self.db.draft(20))
        await dispatcher.feed_update(bot, callback(10, 'admin:country_new', 2))
        message = Message(message_id=2, date=now, chat=Chat(id=10, type='private'),
                          from_user=User(id=10, is_bot=False, first_name='Admin'), text='Канада')
        await dispatcher.feed_update(bot, Update(update_id=3, message=message))
        self.assertEqual((await self.db.countries())[0]['name'], 'Канада')
        self.assertIsNone(await self.db.draft(10))
        await dispatcher.feed_update(bot, callback(10, 'admin:country_new', 4))
        await dispatcher.feed_update(bot, Update(update_id=5, message=message.model_copy(update={'text': '/cancel'})))
        self.assertIsNone(await self.db.draft(10))


class TextTests(unittest.TestCase):
    def test_decimal_precision(self):
        self.assertEqual(price('0,0140'), '0.014')
        self.assertEqual(price('2.000'), '2')
        self.assertEqual(price('0.00000001'), '0.00000001')
        for value in ('NaN', 'Infinity', '-1', '0', '1000001', '0.000000001',
                      '1.00000000000000000000000000000001', 'oops'):
            with self.subTest(value=value), self.assertRaises(CatalogError):
                price(value)

    def test_telegram_entities_with_utf16_offsets(self):
        message = Message(message_id=1, date=datetime.now(timezone.utc),
                          chat=Chat(id=10, type='private'), text='🔥 Текст',
                          entities=[MessageEntity(type='custom_emoji', offset=0, length=2,
                                                  custom_emoji_id='5253959125838090076'),
                                    MessageEntity(type='bold', offset=3, length=5)])
        result = description_from_message(message)
        self.assertIn('emoji-id="5253959125838090076"', result)
        self.assertIn('<b>Текст</b>', result)
        self.assertEqual(description_block('<blockquote>цитата</blockquote>').count('<blockquote>'), 1)
        caption = message.model_copy(update={'text': None, 'entities': None,
                                             'caption': 'Текст', 'caption_entities': [MessageEntity(type='bold', offset=0, length=5)]})
        self.assertEqual(description_from_message(caption), '<b>Текст</b>')


if __name__ == '__main__':
    unittest.main()
