"""Small formatting and parsing helpers shared by bot flows."""
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
import math
import re


def parse_iso_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def short_date(value: object) -> str:
    if not value:
        return "—"
    return str(value)[:10]


def parse_float(text: str) -> float | None:
    normalized = "".join(str(text or "").split()).replace(",", ".")
    try:
        value = float(normalized)
    except Exception:
        return None
    return value if math.isfinite(value) and value >= 0 else None


def format_number(value, precision: int = 8) -> str:
    number = Decimal(str(value)).quantize(Decimal(1).scaleb(-precision), rounding=ROUND_HALF_UP)
    if not number:
        return "0"
    return format(number, "f").rstrip("0").rstrip(".") if precision else format(number, "f")


def human_size(bytes_count: int) -> str:
    size = float(bytes_count)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{bytes_count} B"


def parse_phone(text: str) -> str | None:
    digits = "".join(ch for ch in (text or "") if ch.isdigit())
    if not digits or len(digits) < 10:
        return None
    return f"+{digits}"


def safe_filename_part(value: object, fallback: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.+-]+", "_", str(value or "").strip())
    return cleaned.strip("._") or fallback
