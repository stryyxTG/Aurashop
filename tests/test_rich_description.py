import ast
from datetime import datetime, timezone
import html
from pathlib import Path
import re
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

from aiogram.types import Chat, InlineKeyboardButton, InlineKeyboardMarkup, Message, MessageEntity

from shopbot.rich_description import (
    HTML_DESCRIPTION_PREFIX, description_card_html, description_from_message,
)


SOURCE = Path(__file__).resolve().parents[1] / "shopbot/app.py"


def app_functions(*names, **env):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8-sig"))
    nodes = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in names]
    for node in nodes:
        node.decorator_list = []
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"), env)
    return env


def message(text=None, entities=None, **kwargs):
    return Message(message_id=1, date=datetime.now(timezone.utc), chat=Chat(id=1, type="private"),
                   text=text, entities=entities, **kwargs)


def entity(kind, offset, length, **kwargs):
    return MessageEntity(type=kind, offset=offset, length=length, **kwargs)


class DescriptionTests(unittest.TestCase):
    def setUp(self):
        self.render = app_functions(
            "render_description_html", html=html, re=re,
            HTML_DESCRIPTION_PREFIX=HTML_DESCRIPTION_PREFIX,
            TG_EMOJI_TAG_RE=re.compile(r'<tg-emoji\s+emoji-id=\\?["\']?(\d+)\\?["\']?\s*>(.*?)</tg-emoji>', re.I | re.S),
        )["render_description_html"]

    def test_nested_bold_and_custom_emoji_use_utf16_offsets(self):
        msg = message("😀 OK 🔥", [entity("bold", 3, 5), entity("custom_emoji", 6, 2, custom_emoji_id="123456789012345")])
        saved = description_from_message(msg)
        self.assertEqual(self.render(saved), '😀 <b>OK <tg-emoji emoji-id="123456789012345">🔥</tg-emoji></b>')

    def test_all_common_styles_survive(self):
        tags = {"bold": "b", "italic": "i", "underline": "u", "strikethrough": "s",
                "spoiler": "tg-spoiler", "code": "code", "blockquote": "blockquote"}
        for kind, tag in tags.items():
            with self.subTest(kind=kind):
                self.assertEqual(self.render(description_from_message(message("text", [entity(kind, 0, 4)]))),
                                 f"<{tag}>text</{tag}>")

    def test_links_pre_and_expandable_quotes(self):
        cases = [
            (entity("text_link", 0, 4, url="https://example.com/?a=1&b=2"), '<a href="https://example.com/?a=1&amp;b=2">text</a>'),
            (entity("pre", 0, 4, language="python"), '<pre><code class="language-python">text</code></pre>'),
            (entity("expandable_blockquote", 0, 4), '<blockquote expandable>text</blockquote>'),
        ]
        for formatting, expected in cases:
            with self.subTest(kind=formatting.type):
                self.assertEqual(self.render(description_from_message(message("text", [formatting]))), expected)

    def test_caption_entities_and_literal_html(self):
        msg = message(caption="<b>🔥</b>", caption_entities=[entity("custom_emoji", 3, 2, custom_emoji_id="123456789012345")])
        self.assertEqual(self.render(description_from_message(msg)),
                         '&lt;b&gt;<tg-emoji emoji-id="123456789012345">🔥</tg-emoji>&lt;/b&gt;')

    def test_legacy_text_and_emoji_still_render(self):
        self.assertEqual(self.render('a <b>literal</b> & text'), 'a &lt;b&gt;literal&lt;/b&gt; &amp; text')
        old = '<tg-emoji emoji-id="123456789012345">🔥</tg-emoji>'
        self.assertEqual(self.render(old), old)

    def test_remove_description_even_formatted_minus(self):
        self.assertEqual(description_from_message(message(" - ", [entity("bold", 1, 1)])), "")

    def test_own_quotes_are_not_nested_inside_card_quote(self):
        own_quote = '<blockquote expandable><b>text</b></blockquote>'
        self.assertEqual(description_card_html(own_quote), "\n" + own_quote)
        self.assertEqual(description_card_html("<pre>text</pre>"), "\n<pre>text</pre>")
        self.assertEqual(description_card_html("<code>text</code>"), "\n<code>text</code>")
        self.assertEqual(description_card_html("<b>text</b>"), '\n<blockquote><b>text</b></blockquote>')
        self.assertEqual(description_card_html(""), "")


class DescriptionAdminFlows(unittest.IsolatedAsyncioTestCase):
    async def test_create_and_edit_product_and_department_save_entities(self):
        original = message("Bold 🔥", [entity("bold", 0, 4), entity("custom_emoji", 5, 2, custom_emoji_id="123456789012345")])
        expected = description_from_message(original)
        for handler_name in ("admin_department_create_description", "admin_add_description",
                             "admin_edit_group_new_value", "admin_edit_field_finish"):
            with self.subTest(handler=handler_name):
                state = SimpleNamespace(
                    get_data=AsyncMock(return_value={"edit_group_sample_id": 12, "edit_group_country_id": 2,
                                                    "edit_group_field": "description", "edit_product_id": 12,
                                                    "edit_field": "description"}),
                    update_data=AsyncMock(), set_state=AsyncMock(), clear=AsyncMock(),
                )
                msg = SimpleNamespace(text=original.text, entities=original.entities, html_text=original.html_text,
                                      from_user=SimpleNamespace(id=1), answer=AsyncMock())
                update_product = AsyncMock()
                update_group = AsyncMock(return_value=1)
                env = app_functions(
                    handler_name, Message=Message, FSMContext=object,
                    description_from_message=description_from_message,
                    message_text_with_custom_emoji=lambda _: original.text,
                    is_admin=lambda _: True, cancel_flow_kb=lambda _: None,
                    AdminCatalogStates=SimpleNamespace(waiting_department_extra_code="next"),
                    AdminAddProductStates=SimpleNamespace(waiting_extra_code="next"),
                    update_product_info=update_product, update_product_group_info=update_group,
                    get_product=AsyncMock(), get_product_department=AsyncMock(return_value=None),
                    log_purchase=AsyncMock(), InlineKeyboardMarkup=InlineKeyboardMarkup,
                    InlineKeyboardButton=InlineKeyboardButton,
                )
                await env[handler_name](msg, state)
                if handler_name == "admin_department_create_description":
                    state.update_data.assert_awaited_once_with(department_description=expected)
                elif handler_name == "admin_add_description":
                    state.update_data.assert_awaited_once_with(description=expected)
                elif handler_name == "admin_edit_group_new_value":
                    update_group.assert_awaited_once_with(12, description=expected)
                else:
                    update_product.assert_awaited_once_with(12, description=expected)
