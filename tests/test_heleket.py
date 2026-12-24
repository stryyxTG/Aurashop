import base64
import hashlib
import json
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from shopbot import app


class HeleketEndpointTests(unittest.IsolatedAsyncioTestCase):
    async def test_create_and_poll_use_current_endpoint_and_signed_exact_body(self):
        for method, params in (("payment", {"amount": "1.00", "currency": "USD", "order_id": "test-order"}),
                               ("payment/info", {"uuid": "test-invoice"})):
            with self.subTest(method=method):
                response = SimpleNamespace(status=200, json=AsyncMock(return_value={"state": 0, "result": {}}))
                request_context = AsyncMock()
                request_context.__aenter__.return_value = response
                session = SimpleNamespace(post=Mock(return_value=request_context))
                session_context = AsyncMock()
                session_context.__aenter__.return_value = session
                with patch.object(app.aiohttp, "ClientSession", return_value=session_context), \
                     patch.object(app.settings, "heleket_merchant_uuid", "test-merchant"), \
                     patch.object(app.settings, "heleket_payment_api_key", "test-key"):
                    result = await app.call_heleket(method, params)
                args, kwargs = session.post.call_args
                self.assertEqual(args[0], "https://api.heleket.hk/v1/" + method)
                self.assertEqual(json.loads(kwargs["data"]), params)
                expected_sign = hashlib.md5(base64.b64encode(kwargs["data"]) + b"test-key").hexdigest()
                self.assertEqual(kwargs["headers"]["sign"], expected_sign)
                self.assertFalse(kwargs["allow_redirects"])
                self.assertTrue(app.heleket_success(result))
