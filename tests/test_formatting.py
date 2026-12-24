import unittest
from datetime import datetime, timezone

from shopbot.formatting import (
    format_number,
    human_size,
    parse_float,
    parse_iso_datetime,
    parse_phone,
    safe_filename_part,
    short_date,
)


class FormattingTests(unittest.TestCase):
    def test_iso_dates_are_normalized_to_utc(self):
        self.assertEqual(
            parse_iso_datetime("2026-01-01T03:00:00+03:00"),
            datetime(2026, 1, 1, tzinfo=timezone.utc),
        )
        self.assertIsNone(parse_iso_datetime("invalid"))

    def test_input_helpers(self):
        self.assertEqual(parse_float(" 12,50 "), 12.5)
        self.assertIsNone(parse_float("-1"))
        self.assertEqual(parse_phone("+1 (234) 567-8901"), "+12345678901")
        self.assertIsNone(parse_phone("123"))

    def test_equivalent_decimal_inputs_and_non_finite_numbers(self):
        for text in ("0,014", "0.014", ".014", "0.0140", "0,014000"):
            self.assertEqual(parse_float(text), 0.014)
        self.assertEqual(parse_float("1\u202f234,50"), 1234.5)
        for text in ("nan", "inf", "Infinity", "-inf", "1e999", "1,2,3"):
            self.assertIsNone(parse_float(text))

    def test_number_display_trims_only_fractional_zeros(self):
        for value, expected in ((88, "88"), (88.0000, "88"), (88.50, "88.5"),
                                (100, "100"), (0.014, "0.014"), (0, "0"),
                                (1.414, "1.414"), (-0.0, "0")):
            self.assertEqual(format_number(value), expected)
        self.assertEqual(format_number("88.12345678"), "88.12345678")

    def test_display_helpers(self):
        self.assertEqual(human_size(1024), "1.0 KB")
        self.assertEqual(short_date("2026-01-01T00:00:00"), "2026-01-01")
        self.assertEqual(safe_filename_part("../hello world", "file"), "hello_world")


if __name__ == "__main__":
    unittest.main()
