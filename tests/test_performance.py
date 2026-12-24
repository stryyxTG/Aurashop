from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from aiogram import Bot
from aiogram.methods import AnswerCallbackQuery
from aiogram.types import CallbackQuery, User

from shopbot import app
from shopbot.performance import SlowUpdateMiddleware


class NavigationPerformanceTests(unittest.IsolatedAsyncioTestCase):
    async def test_navigation_with_real_aiogram_callback_methods(self):
        bot = Bot(token="123456:placeholder")
        try:
            for handler_name, callback, render_name, needs_state in (
                ("menu_home", "menu_home", "show_home", True),
                ("menu_catalog", "menu_catalog", "render_accounts_catalog_entry", True),
                ("catalog_accounts", "catalog_accounts", "render_accounts_country_list", False),
            ):
                with self.subTest(handler=handler_name):
                    query = CallbackQuery(id="1", from_user=User(id=1, is_bot=False, first_name="User"),
                                          chat_instance="1", data=callback).as_(bot)
                    state = SimpleNamespace(update_data=AsyncMock())
                    with patch.object(bot.session, "make_request", AsyncMock(return_value=True)) as request, \
                         patch.object(app, "ensure_known_user", AsyncMock()), \
                         patch.object(app, render_name, AsyncMock()) as render:
                        args = (query, state) if needs_state else (query,)
                        await getattr(app, handler_name)(*args)
                    self.assertIsInstance(request.await_args.args[1], AnswerCallbackQuery)
                    render.assert_awaited_once()
        finally:
            await bot.session.close()

    async def test_home_confirms_callback_before_rendering(self):
        calls = []
        query = SimpleNamespace(answer=AsyncMock(side_effect=lambda: calls.append("ack")))
        state = SimpleNamespace(update_data=AsyncMock())
        with patch.object(app, "ensure_known_user", AsyncMock()):
            with patch.object(app, "show_home", AsyncMock(side_effect=lambda _: calls.append("render"))):
                await app.menu_home(query, state)
        self.assertEqual(calls, ["ack", "render"])

    async def test_country_list_is_read_once_when_opening_catalog(self):
        countries = [{"country_id": 1, "country": "A", "total": 2, "icon_custom_emoji_id": None},
                     {"country_id": 2, "country": "B", "total": 3, "icon_custom_emoji_id": None}]
        query = SimpleNamespace(message=object())
        with patch.object(app, "list_country_counts", AsyncMock(return_value=countries)) as read, \
             patch.object(app, "safe_edit", AsyncMock()) as edit:
            await app.render_accounts_catalog_entry(query, object())
        read.assert_awaited_once()
        keyboard = edit.await_args.args[2]
        self.assertEqual([row[0].text for row in keyboard.inline_keyboard[:2]], ["A (2)", "B (3)"])

    async def test_empty_country_list_is_not_read_again(self):
        with patch.object(app, "list_country_counts", AsyncMock(return_value=[])) as read, \
             patch.object(app, "safe_edit", AsyncMock()):
            await app.render_accounts_catalog_entry(SimpleNamespace(message=object()), object())
        read.assert_awaited_once()

    async def test_slow_failed_handler_is_logged_without_callback_parameters(self):
        event = CallbackQuery(id="1", from_user=User(id=1, is_bot=False, first_name="User"),
                              chat_instance="1", data="code_digit:secret-value")
        handler = AsyncMock(side_effect=RuntimeError("test failure"))
        with patch("shopbot.performance.time.monotonic", side_effect=[10, 12]), \
             self.assertLogs("shopbot.performance", level="WARNING") as captured:
            with self.assertRaises(RuntimeError):
                await SlowUpdateMiddleware()(handler, event, {})
        self.assertIn("route=code_digit", captured.output[0])
        self.assertIn("elapsed_ms=2000", captured.output[0])
        self.assertNotIn("secret-value", captured.output[0])
