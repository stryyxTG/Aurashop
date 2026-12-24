"""Versions verified against the installed, generated Telethon schema."""
import telethon
from telethon.tl import alltlobjects

TELETHON_VERSION = "1.46.0"
TELEGRAM_API_LAYER = 233
DEFAULT_APP_VERSION = "7.4.7"


def validate_telegram_runtime():
    if telethon.__version__ != TELETHON_VERSION or alltlobjects.LAYER != TELEGRAM_API_LAYER:
        raise RuntimeError(
            f"Требуется Telethon {TELETHON_VERSION} с API layer {TELEGRAM_API_LAYER}; "
            f"установлены Telethon {telethon.__version__}, layer {alltlobjects.LAYER}. "
            "Обновите зависимости: python -m pip install -r requirements.txt"
        )
