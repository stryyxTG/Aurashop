import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from shopbot import app


class OrderSafetyTests(unittest.IsolatedAsyncioTestCase):
    async def test_uncertain_provider_result_requires_review_without_refund(self):
        order = {"username": "buyer"}
        with patch.object(app, "create_apifragment_task", AsyncMock(side_effect=TimeoutError("timeout"))), \
             patch.object(app, "mark_service_order_for_review", AsyncMock()) as mark, \
             patch.object(app, "reject_service_order_external", AsyncMock()) as refund, \
             patch.object(app, "get_service_order", AsyncMock(return_value=order)), \
             patch.object(app, "service_order_caption_from_row", return_value="Order"), \
             patch.object(app, "log_purchase", AsyncMock()), \
             patch.object(app, "bot", SimpleNamespace(send_message=AsyncMock())), \
             patch.object(app, "settings", SimpleNamespace(admin_ids={42})):
            result = await app.finalize_service_order_via_api(
                order_id=1, service_type="stars", service_label="Stars", recipient="@buyer",
                quantity=50, user=SimpleNamespace(id=10), amount=1,
            )
            self.assertFalse(result[0])
            mark.assert_awaited_once_with(1, "timeout")
            refund.assert_not_awaited()

    async def test_reset_keeps_created_or_database_backed_sessions(self):
        data = {"bulk_sessions": ["created", "in_db", "temporary"], "created_upload_paths": ["created"]}
        state = SimpleNamespace(get_state=AsyncMock(return_value=app.AdminAddProductStates.waiting_extra_code.state),
                                get_data=AsyncMock(return_value=data), clear=AsyncMock())
        with patch.object(app, "is_admin", return_value=True), \
             patch.object(app.session_manager, "cleanup", AsyncMock()), \
             patch.object(app, "product_uses_session_path", AsyncMock(side_effect=lambda path: path == "in_db")), \
             patch.object(app, "discard_session_files", Mock()) as discard:
            await app.reset_active_action(1, state)
            discard.assert_called_once_with("temporary")

