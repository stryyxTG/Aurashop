from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from shopbot import app, config
from shopbot.formatting import parse_float
from shopbot.pricing import converted_amount_ceiling, multiply_price


class PricingTests(unittest.IsolatedAsyncioTestCase):
    def test_stars_totals_do_not_depend_on_trailing_zeros(self):
        for rate in ("0.014", "0.0140", "0,014000", ".014"):
            self.assertEqual(multiply_price(parse_float(rate), 100), 1.4)
            self.assertEqual(multiply_price(parse_float(rate), 101), 1.414)
        self.assertEqual(multiply_price(0.14, 100), 14)

    async def test_exact_ruble_boundary_does_not_add_an_extra_ruble(self):
        # Binary floats used to produce 110.00000000000001 -> ceil -> 111.
        with patch.object(app, "get_usd_to_payment_rate", AsyncMock(return_value=(100, "test"))):
            quote = await app.build_topup_quote("ru", 1.1)
        self.assertEqual(quote["payment_amount"], 110)
        self.assertEqual(converted_amount_ceiling(1.101, 100), 111)

    async def test_display_preserves_fractional_star_rate(self):
        with patch.object(app.settings, "currency", "$"), \
             patch.object(app, "get_usd_to_rub_display_rate", AsyncMock(return_value=100)):
            self.assertEqual(await app.fmt_price_with_rub(0.014), "$0.014 <i>(≈ 2 ₽)</i>")
            self.assertEqual(await app.fmt_price_with_rub(multiply_price(0.14, 100)), "$14 <i>(≈ 1400 ₽)</i>")
            self.assertEqual(app.fmt_money(1.414), "$1.414")
            text = app.manual_topup_requisites("ru", {"credit_amount": 1, "payment_amount": 88,
                                                    "payment_currency": "RUB", "rate": 88})
        self.assertIn("К оплате:</b> 88 RUB", text)
        self.assertIn("Курс:</b> $1 = 88 RUB", text)

    def test_admin_star_price_overrides_environment_and_accepts_comma(self):
        with patch.object(config, "_load_raw_config", return_value={"BOT_TOKEN": "123:placeholder", "API_ID": 1, "ADMIN_IDS": [1],
                          "API_HASH": "test", "STARS_RATE_USD": "0,014"}), \
             patch.dict(config.os.environ, {"STARS_RATE_USD": "1.4"}):
            self.assertEqual(config.load_settings().stars_rate_usd, 0.014)
        self.assertEqual(config._parse_float("Infinity", 1.4), 1.4)

    async def test_custom_quantity_uses_same_total_as_package(self):
        state = SimpleNamespace(update_data=AsyncMock(), set_state=AsyncMock())
        msg = SimpleNamespace(text="100", from_user=SimpleNamespace(id=1), answer=AsyncMock())
        with patch.object(app, "STARS_RATE_USD", 0.014), \
             patch.object(app, "ensure_known_user", AsyncMock()), \
             patch.object(app, "get_balance", AsyncMock(return_value=10)), \
             patch.object(app, "fmt_price_with_rub", AsyncMock(return_value="$1.4")):
            await app.service_stars_quantity(msg, state)
        self.assertEqual(state.update_data.await_args.kwargs["service_amount"], 1.4)
