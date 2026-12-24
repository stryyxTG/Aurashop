"""Normalized check outcomes; exception messages never enter persisted results."""
import asyncio
from datetime import datetime, timedelta, timezone
import sqlite3

from telethon import errors
from .session_handoff import SessionHandedOffError


def outcome(state, code=None, message=None, *, retry_seconds=None, **profile):
    now = datetime.now(timezone.utc)
    return dict(alive=state == 'authorized', dead=state == 'unauthorized',
                frozen=state == 'restricted', check_state=state, error_code=code,
                error=message or '', checked_at=now.isoformat(),
                retry_at=(now + timedelta(seconds=retry_seconds)).isoformat() if retry_seconds is not None else None,
                **profile)


def classify_error(exc):
    if isinstance(exc, errors.FloodWaitError):
        return outcome('temporary_error', 'FLOOD_WAIT', 'Telegram требует отложить повторную проверку.',
                       retry_seconds=max(1, int(exc.seconds)))
    if isinstance(exc, (errors.AuthKeyDuplicatedError, errors.AuthKeyUnregisteredError,
                        errors.SessionRevokedError, errors.UnauthorizedError,
                        errors.UserDeactivatedError, errors.UserDeactivatedBanError,
                        errors.PhoneNumberBannedError)):
        return outcome('unauthorized', 'AUTHORIZATION_LOST', 'Telegram подтвердил недоступность авторизации.')
    if isinstance(exc, SessionHandedOffError):
        return outcome('unknown', 'HANDED_OFF', 'Авторизация передана покупателю; подключение запрещено.')
    if isinstance(exc, FileNotFoundError):
        return outcome('unknown', 'SESSION_MISSING', 'Файл сессии отсутствует.')
    if isinstance(exc, (ValueError, sqlite3.DatabaseError)):
        return outcome('unknown', 'INVALID_INPUT', 'Проверьте формат сессии, JSON и настройки подключения.')
    if isinstance(exc, (asyncio.TimeoutError, OSError, ConnectionError, errors.ServerError)):
        return outcome('temporary_error', 'CONNECTION_FAILED', 'Временная ошибка соединения или тайм-аут.', retry_seconds=30)
    return outcome('unknown', 'UNEXPECTED_ERROR', 'Результат не установлен; требуется проверка оператором.')
