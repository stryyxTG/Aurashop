"""Decimal multiplication before converting prices back to database floats."""
from decimal import Decimal, ROUND_CEILING


def multiply_price(unit_price, quantity) -> float:
    return float(Decimal(str(unit_price)) * Decimal(str(quantity)))


def converted_amount_ceiling(amount, rate) -> int:
    converted = Decimal(str(amount)) * Decimal(str(rate))
    return int(converted.to_integral_value(rounding=ROUND_CEILING))
