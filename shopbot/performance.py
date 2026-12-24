"""Measure slow updates without logging message text or callback parameters."""
import logging
import time

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery

logger = logging.getLogger(__name__)


class SlowUpdateMiddleware(BaseMiddleware):
    def __init__(self, threshold_seconds: float = 1.0):
        self.threshold_seconds = threshold_seconds

    async def __call__(self, handler, event, data):
        started = time.monotonic()
        try:
            return await handler(event, data)
        finally:
            elapsed = time.monotonic() - started
            if elapsed >= self.threshold_seconds:
                route = (event.data or "").partition(":")[0] if isinstance(event, CallbackQuery) else "message"
                logger.warning("Slow bot update | route=%s elapsed_ms=%.0f", route, elapsed * 1000)
