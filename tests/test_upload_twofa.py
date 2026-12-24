import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

from shopbot.account_archive import read_twofa_password


class TwofaTests(unittest.TestCase):
    def test_aliases_and_flags(self):
        for key in ("2FA", "twoFA", "twofa_password", "twoFaPassword", "cloud_password", "password"):
            self.assertEqual(read_twofa_password({key: " secret "}), " secret ")
        self.assertEqual(read_twofa_password({"twoFA": False, "password": "real"}), "real")
        for value in (None, True, False, "null", "None", "false", "-", ""):
            self.assertEqual(read_twofa_password({"twoFA": value}), "")


class UploadFlowTests(unittest.IsolatedAsyncioTestCase):
    async def test_done_skips_common_password_prompt(self):
        # Execute the real handler without initializing the Telegram bot or production DB.
        source = Path(__file__).resolve().parents[1] / "shopbot" / "app.py"
        tree = ast.parse(source.read_text(encoding="utf-8-sig"))
        handler = next(n for n in tree.body if isinstance(n, ast.AsyncFunctionDef) and n.name == "bulk_sessions_done")
        handler.decorator_list = []
        env = {"CallbackQuery": object, "FSMContext": object,
               "ensure_known_user": AsyncMock(), "is_admin": lambda _: True,
               "prompt_admin_add_country": AsyncMock()}
        exec(compile(ast.Module(body=[handler], type_ignores=[]), str(source), "exec"), env)
        query = SimpleNamespace(answer=AsyncMock(), from_user=SimpleNamespace(id=1), message=object())
        state = SimpleNamespace(get_data=AsyncMock(return_value={"bulk_sessions": ["a.session", "b.session"]}),
                                update_data=AsyncMock())
        await env["bulk_sessions_done"](query, state)
        env["prompt_admin_add_country"].assert_awaited_once()
        state.update_data.assert_awaited_once_with(twofa_password="")
