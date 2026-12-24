import ast
import html
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock


class AdminScanTests(unittest.IsolatedAsyncioTestCase):
    async def test_country_and_department_use_all_accounts_and_wait_between_them(self):
        source = Path(__file__).resolve().parents[1] / "shopbot" / "app.py"
        tree = ast.parse(source.read_text(encoding="utf-8-sig"))
        handler = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "run_admin_scan")
        products = [{"product_id": i, "status": "available"} for i in (1, 2, 3)]
        for scope in ({"scan_country": "USA"}, {"scan_sample_product_id": -7}):
            with self.subTest(scope=scope):
                sleep = AsyncMock()
                env = {
                    "CallbackQuery": object, "FSMContext": object, "html": html,
                    "asyncio": SimpleNamespace(sleep=sleep),
                    "ensure_known_user": AsyncMock(), "is_admin": lambda _: True,
                    "safe_edit": AsyncMock(), "BTN_ICON_ADMIN": "icon",
                    "InlineKeyboardButton": lambda **kw: kw, "InlineKeyboardMarkup": lambda **kw: kw,
                    "list_products": AsyncMock(return_value=products),
                    "list_products_in_department": AsyncMock(return_value=products),
                    "session_manager": SimpleNamespace(verify_account_alive=AsyncMock(return_value={
                        "alive": True, "phone": "", "user_id": 1, "username": "", "first_name": "User"})),
                    "update_product_info": AsyncMock(), "mark_available_product_dead": AsyncMock(),
                    "SessionHandedOffError": RuntimeError,
                }
                exec(compile(ast.Module(body=[handler], type_ignores=[]), str(source), "exec"), env)
                state = SimpleNamespace(get_data=AsyncMock(return_value={**scope, "scan_interval": 30}),
                                        update_data=AsyncMock())
                query = SimpleNamespace(from_user=SimpleNamespace(id=1), answer=AsyncMock(),
                                        message=SimpleNamespace(edit_text=AsyncMock()))
                await env["run_admin_scan"](query, state)
                self.assertEqual(env["session_manager"].verify_account_alive.await_count, 3)
                self.assertEqual(sleep.await_count, 2)
                sleep.assert_awaited_with(30)
                if "scan_country" in scope:
                    env["list_products"].assert_awaited_once_with(country="USA", status="available", limit=-1)
                else:
                    env["list_products_in_department"].assert_awaited_once_with(-7, limit=-1)
