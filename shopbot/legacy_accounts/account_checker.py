"""Bounded, read-only checks shared by imports, admin actions and checkout."""
import asyncio
import logging
import time

from . import check_store
from .check_results import classify_error, outcome
from .session_handoff import authorization_id

logger = logging.getLogger(__name__)


class AccountChecker:
    def __init__(self, manager):
        self.manager = manager
        self.slots = asyncio.Semaphore(manager.settings.account_check_concurrency)

    async def _execute(self, operation, *, path):
        acquired = False
        identity = None
        stage = 'подготовка'
        started = time.monotonic()
        try:
            identity = authorization_id(path)
            retry = await check_store.session_retry(identity)
            if retry:
                result = outcome('temporary_error', retry['error_code'], 'Проверка отложена до разрешённого времени.')
                result['retry_at'] = retry['next_check_at']
                return result
            stage = 'ожидание очереди'
            await asyncio.wait_for(self.slots.acquire(), self.manager.settings.account_check_queue_timeout)
            acquired = True
            stage = 'общий лимит времени проверки'
            result = await asyncio.wait_for(operation(), self.manager.settings.account_check_timeout)
        except Exception as exc:
            result = classify_error(exc)
            if isinstance(exc, asyncio.TimeoutError):
                result['error'] += f' Этап: {stage}. Повторите проверку через 30 секунд.'
            logger.warning('Account check failed | stage=%s error_type=%s duration=%.2f',
                           stage, type(exc).__name__, time.monotonic() - started)
        finally:
            if acquired:
                self.slots.release()
        await check_store.save_session_retry(identity, result)
        return result

    async def check_file(self, path, metadata=None, proxy_settings=None):
        return await self._execute(lambda: self.manager._probe_session_file(path, metadata, proxy_settings), path=path)

    async def check_product(self, product_id, *, force=True):
        ticket = await check_store.acquire_check(
            product_id, max_age=0 if force else self.manager.settings.account_check_max_age,
            lease_seconds=self.manager.settings.account_check_timeout + self.manager.settings.account_check_queue_timeout + 60)
        reason = ticket['reason']
        if reason == 'CACHED':
            p = ticket['product']
            from .session_handoff import ensure_server_access
            from .session_access import session_lock
            try:
                async with session_lock(p['session_path']):
                    await ensure_server_access(p['session_path'])
            except Exception as exc:
                return classify_error(exc)
            result = outcome('authorized', user_id=p['telegram_id'], phone=p['phone'],
                             username=p['username'], first_name=p['first_name'], twofa_enabled=None)
            result.update(checked_at=ticket['check']['checked_at'], cached=True)
            return result
        if reason != 'ACQUIRED':
            result = outcome('unknown', reason, 'Проверка отложена либо состояние товара не допускает подключение.')
            result['retry_at'] = ticket.get('retry_at')
            return result
        owner, version = ticket['owner'], ticket['version']
        started = time.monotonic()
        saved = False
        try:
            async def run():
                # Re-read under the session lock inside the adapter too.
                proxy = await self.manager._load_product_proxy(product_id)
                return await self.manager._probe_session_file(ticket['product']['session_path'], proxy_settings=proxy,
                                                              ownership=(product_id, owner, version))
            result = await self._execute(run, path=ticket['product']['session_path'])
            saved = await check_store.finish_check(product_id, owner, version, result)
            if not saved:
                return outcome('unknown', 'STALE_RESULT', 'Товар изменился; устаревший результат проверки отклонён.')
            logger.info("Account check completed | product=%s | state=%s | code=%s | duration=%.2f",
                        product_id, result['check_state'], result['error_code'], time.monotonic() - started)
            return result
        finally:
            if not saved:
                await check_store.release_check(product_id, owner, version)
