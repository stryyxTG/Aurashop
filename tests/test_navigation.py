import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from shopbot import app
from shopbot.keyboards import admin_product_group_kb, cart_kb


class CatalogNavigationTests(unittest.IsolatedAsyncioTestCase):
    async def test_existing_department_enters_completion_state_before_import(self):
        current_state = app.AdminAddProductStates.waiting_department.state

        async def set_state(value):
            nonlocal current_state
            current_state = value.state

        state = SimpleNamespace(get_state=AsyncMock(side_effect=lambda: current_state),
                                set_state=AsyncMock(side_effect=set_state),
                                get_data=AsyncMock(return_value={'country': 'USA'}), update_data=AsyncMock())
        query = SimpleNamespace(data='add_department:12', answer=AsyncMock(),
                                from_user=SimpleNamespace(id=1), message=object())

        async def finish(*_):
            guard = app.ActiveFlowGuardMiddleware()
            for callback in ('admin_retry_import', 'admin_replace_import', 'admin_add_force_duplicates'):
                self.assertTrue(guard._is_allowed_callback(current_state, callback), callback)

        group = dict(title='USA', country='USA', price=2, description='', extra_code='')
        with patch.object(app, 'get_product_department', AsyncMock(return_value=group)), \
             patch.object(app, 'finish_admin_add_products', AsyncMock(side_effect=finish)) as run:
            await app.admin_add_department(query, state)
        self.assertEqual(current_state, app.AdminAddProductStates.waiting_extra_code.state)
        run.assert_awaited_once_with(query.message, state, 1)

    def test_import_retry_is_allowed_only_at_import_completion_step(self):
        guard = app.ActiveFlowGuardMiddleware()
        self.assertTrue(guard._is_allowed_callback(
            app.AdminAddProductStates.waiting_extra_code.state, "admin_retry_import"
        ))
        self.assertFalse(guard._is_allowed_callback(
            app.AdminAddProductStates.waiting_country.state, "admin_retry_import"
        ))

    async def test_import_retry_runs_for_admin_with_saved_files(self):
        state = SimpleNamespace(get_data=AsyncMock(return_value={"title": "USA", "bulk_sessions": ["saved.session"]}))
        query = SimpleNamespace(from_user=SimpleNamespace(id=1), answer=AsyncMock(), message=object())
        with patch.object(app, "is_admin", return_value=True), \
             patch.object(app, "finish_admin_add_products", AsyncMock()) as finish:
            await app.admin_retry_import(query, state)
        finish.assert_awaited_once_with(query.message, state, 1)

    def test_custom_stars_quantity_can_be_cancelled(self):
        guard = app.ActiveFlowGuardMiddleware()
        self.assertTrue(guard._is_allowed_callback(
            app.ServiceOrderStates.waiting_stars_quantity.state, "service_order_cancel"
        ))

    async def test_return_from_cart_preserves_skipped_catalog_levels(self):
        for mode, expected in (("h", "menu_home"), ("s", "catalog_accounts"),
                               ("m", "catalog_country_list:7:m:2"),
                               ("c", "catalog_country_list:7:c:2")):
            with self.subTest(mode=mode), patch.object(app, "ensure_known_user", AsyncMock()), \
                 patch.object(app, "get_product_department", AsyncMock(return_value={"sample_product_id": 12})), \
                 patch.object(app, "_render_product_group_detail", AsyncMock()) as render:
                query = SimpleNamespace(data=f"product_group:12:c7:2:{mode}", answer=AsyncMock())
                await app.product_group_view(query, object())
                self.assertEqual(render.await_args.kwargs["back_callback"], expected)

    def test_stock_group_navigation_retains_origin_and_page(self):
        keyboard = admin_product_group_kb(12, 7, page=1, total_pages=3, stock_page=4)
        callbacks = [button.callback_data for row in keyboard.inline_keyboard for button in row]
        self.assertIn("admin_product_group:12:7:0:s4", callbacks)
        self.assertIn("admin_product_group:12:7:2:s4", callbacks)
        self.assertIn("admin_stock_country_id:7:4", callbacks)

    def test_cart_with_only_unavailable_items_can_be_cleared(self):
        keyboard = cart_kb(can_checkout=False, can_clear=True)
        callbacks = [button.callback_data for row in keyboard.inline_keyboard for button in row]
        self.assertIn("cart_clear_ask", callbacks)
        self.assertNotIn("cart_checkout", callbacks)


if __name__ == "__main__":
    unittest.main()
