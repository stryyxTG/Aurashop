from __future__ import annotations

import asyncio
import inspect
import json
import logging
import re
import shutil
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from telethon.errors import (
    AuthKeyDuplicatedError,
    AuthKeyUnregisteredError,
    SessionRevokedError,
    UserDeactivatedError,
    UserDeactivatedBanError,
    FloodWaitError,
    PasswordHashInvalidError,
    PhoneCodeExpiredError,
    PhoneCodeInvalidError,
    PhoneNumberBannedError,
    PhoneNumberFloodError,
    PhoneNumberInvalidError,
    SessionPasswordNeededError,
)
from telethon.tl.functions.account import GetAuthorizationsRequest, ResetAuthorizationRequest
from telethon.tl.functions.help import GetAppConfigRequest

from .config import Settings
from .account_metadata import normalize_account_metadata, read_session_metadata
from .device_profiles import configured_profile
from .session_access import close_session_client, serialized_session, track_client
from .session_format import prepare_session
from .db import (
    get_product_session_path,
    get_product_country_proxy,
    get_product,
    update_product_session_path,
)
from .paths import product_session_base_path, temp_session_base_path
from .proxy_store import ProxyStoreError, load_global_proxy
from .proxy_utils import build_telegram_client, format_proxy_summary, normalize_proxy_settings

logger = logging.getLogger(__name__)
LOGIN_STEP_TIMEOUT = 25


@dataclass(slots=True)
class ActiveLogin:
    login_id: str
    phone: str
    temp_session_base: Path
    client: object
    phone_code_hash: str
    proxy_settings: dict | None = None
    password_used: str = ""
    metadata: dict | None = None


class LoginExpiredError(RuntimeError):
    pass


class ShopSessionManager:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.active: dict[int, ActiveLogin] = {}
        from .account_checker import AccountChecker
        self.checker = AccountChecker(self)
        self._connect_slots = asyncio.Semaphore(settings.telegram_connection_parallel)

    async def cleanup(self, admin_id: int) -> None:
        flow = self.active.pop(admin_id, None)
        if not flow:
            return
        try:
            await close_session_client(flow.client)
        except Exception:
            pass
        for suffix in (".session", ".session-journal", ".session-wal", ".session-shm"):
            path = Path(f"{flow.temp_session_base}{suffix}")
            if path.exists():
                try:
                    path.unlink()
                except Exception:
                    pass

    def _cleanup_temp_files(self, temp_session_base: Path) -> None:
        for suffix in (".session", ".session-journal", ".session-wal", ".session-shm"):
            path = Path(f"{temp_session_base}{suffix}")
            if path.exists():
                try:
                    path.unlink()
                except Exception:
                    logger.warning("Could not remove temp session file: %s", path)

    _read_session_metadata = staticmethod(read_session_metadata)

    def _build_client(self, session_base: Path, proxy_settings: dict | None,
                      metadata: dict | None = None, *, connection=None, client_factory=None, read_only=False):
        session_file = Path(session_base)
        if not str(session_file).endswith('.session'):
            session_file = Path(str(session_file) + '.session')
        if metadata is None and session_file.is_file() and not session_file.with_suffix('.json').is_file():
            raise ValueError('JSON существующей сессии отсутствует; параметры подключения не подменяются настройками шопа.')
        raw = metadata if metadata is not None else self._read_session_metadata(session_file)
        profile = normalize_account_metadata(raw, session_file.name, settings=self.settings)
        proxy = normalize_proxy_settings(proxy_settings)
        if self.settings.require_proxy_for_login and proxy is None:
            raise RuntimeError("Прокси обязателен, но не настроен. Подключение отменено.")
        logger.info("Telegram client configured | metadata=%s | route=%s",
                    "explicit" if metadata is not None else "sidecar_or_defaults",
                    proxy["type"] if proxy else "direct")
        effective_session = prepare_session(session_file)
        client = track_client(build_telegram_client(
            effective_session, profile["app_id"], profile["app_hash"], proxy,
            device_model=profile["device"], system_version=profile["sdk"],
            app_version=profile["app_version"], lang_code=profile["lang_code"],
            system_lang_code=profile["system_lang_code"], connection=connection,
            client_factory=client_factory,
            **(dict(receive_updates=False, request_retries=0, connection_retries=0,
                    retry_delay=5, timeout=20) if read_only else {}),
        ))
        client._shop_metadata_identity = {"telegram_id": profile.get("telegram_id"), "phone": profile.get("phone")}
        return client

    @staticmethod
    def _validate_metadata_identity(client, me):
        if me is None:
            raise RuntimeError("Telegram не вернул профиль авторизованного пользователя.")
        expected = getattr(client, "_shop_metadata_identity", {})
        user_id = expected.get("telegram_id")
        if user_id not in (None, "") and str(user_id) != str(me.id):
            raise ValueError("Telegram ID в JSON не соответствует аккаунту сессии.")
        phone = re.sub(r"\D", "", str(expected.get("phone") or ""))
        actual = re.sub(r"\D", "", str(getattr(me, "phone", "") or ""))
        if phone and actual and phone != actual:
            raise ValueError("Телефон в JSON не соответствует аккаунту сессии.")

    def _load_login_proxy(self) -> dict | None:
        try:
            proxy_settings = normalize_proxy_settings(load_global_proxy())
        except ProxyStoreError as exc:
            raise RuntimeError("Proxy configuration is invalid. Configure it again in the admin panel.") from exc
        if self.settings.require_proxy_for_login and not proxy_settings:
            raise RuntimeError("A proxy is required for login but is not configured.")
        return proxy_settings

    async def _load_product_proxy(self, product_id: int) -> dict | None:
        """Country proxy wins; the global proxy is the safe fallback."""
        country_proxy = await get_product_country_proxy(product_id)
        if country_proxy:
            return normalize_proxy_settings(country_proxy)
        return self._load_login_proxy()

    async def _get_product_session_path(self, product_id: int) -> str | None:
        session_path = get_product_session_path(product_id)
        if inspect.isawaitable(session_path):
            session_path = await session_path
        return session_path

    @serialized_session()
    async def logout_and_delete_product_session(self, product_id: int, *, require_logout: bool = False) -> dict:
        session_path = await self._get_product_session_path(product_id)
        if not session_path:
            return {
                "ok": False,
                "logged_out": False,
                "already_unauthorized": False,
                "files_removed": 0,
                "error": "session_path_empty",
            }

        session_file = Path(session_path)
        proxy_settings = None
        client = None
        logged_out = False
        already_unauthorized = False
        error = ""
        try:
            proxy_settings = await self._load_product_proxy(product_id)
            if not session_file.exists():
                error = "session_file_missing"
            else:
                client = self._build_client(session_file, proxy_settings)
                await self._connect_with_backoff(client, max_retries=1)
                if await self._run_once(client.is_user_authorized()):
                    await self._run_once(client.log_out())
                    logged_out = True
                else:
                    already_unauthorized = True
        except Exception:
            error = "logout_failed"
            logger.exception("Could not logout product session #%s", product_id)
        finally:
            if client:
                try:
                    await close_session_client(client)
                except Exception:
                    pass

        logout_confirmed = logged_out or already_unauthorized
        if require_logout and not logout_confirmed:
            return {
                "ok": False,
                "logged_out": logged_out,
                "already_unauthorized": already_unauthorized,
                "files_removed": 0,
                "error": error or "logout_not_confirmed",
            }

        files_removed = 0
        candidates = {session_file}
        base_text = str(session_file)
        if base_text.endswith(".session"):
            base_text = base_text[:-8]
        for suffix in (".session", ".session-journal", ".session-wal", ".session-shm"):
            candidates.add(Path(f"{base_text}{suffix}"))
            candidates.add(Path(f"{base_text}.telethon{suffix}"))
        for path in candidates:
            if path.exists():
                try:
                    path.unlink()
                    files_removed += 1
                except Exception:
                    logger.warning("Could not remove product session file: %s", path)

        # Keep the path available for another cleanup attempt if unlink failed.
        if not any(path.exists() for path in candidates):
            await update_product_session_path(product_id, "")
        return {
            "ok": logout_confirmed or files_removed > 0,
            "logged_out": logged_out,
            "already_unauthorized": already_unauthorized,
            "files_removed": files_removed,
            "error": error,
        }

    def _parse_dt(self, value: str | None) -> datetime:
        if not value:
            return datetime.now(timezone.utc) - timedelta(minutes=10)
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)

    async def _connect_with_backoff(self, client, max_retries: int = 2, base_delay: float = 1.0) -> None:
        for attempt in range(max_retries):
            try:
                async with self._connect_slots:
                    await asyncio.wait_for(client.connect(), timeout=LOGIN_STEP_TIMEOUT)
                if not client.is_connected():
                    raise ConnectionError("Telethon не установил соединение.")
                return
            except (ValueError, OSError, ConnectionError, EOFError, asyncio.IncompleteReadError, asyncio.TimeoutError) as e:
                if attempt == max_retries - 1:
                    raise
                logger.warning("Telegram connect failed on attempt %s/%s: %s", attempt + 1, max_retries, e)
                # A failed connect can leave Telethon's sender in a half-open
                # state.  Reusing it produces "User is already connected" and
                # makes the next retry wait for the dead socket to time out.
                try:
                    await client.disconnect()
                except Exception:
                    pass
                delay = base_delay * (2 ** attempt)
                await asyncio.sleep(delay)

    async def _run_once(self, awaitable, *, timeout: int = LOGIN_STEP_TIMEOUT):
        return await asyncio.wait_for(awaitable, timeout=timeout)

    def _format_login_error(self, exc: Exception, proxy_settings: dict | None = None) -> str:
        if isinstance(exc, PhoneNumberBannedError):
            return "Номер забанен/заморожен Telegram и не может войти через API."
        if isinstance(exc, PhoneNumberInvalidError):
            return "Telegram считает номер некорректным."
        if isinstance(exc, PhoneNumberFloodError):
            return "Слишком много попыток входа по этому номеру. Нужно подождать."
        if isinstance(exc, FloodWaitError):
            return f"Telegram просит подождать {exc.seconds} сек. перед новой попыткой."
        if isinstance(exc, PhoneCodeExpiredError):
            return "Код уже истёк. Начни добавление заново."
        if isinstance(exc, PasswordHashInvalidError):
            return "Неверный пароль 2FA."

        details = str(exc).strip() or type(exc).__name__
        if proxy_settings:
            return (
                "Не удалось выполнить вход через заданный прокси.\n\n"
                f"{format_proxy_summary(proxy_settings)}\n\n"
                f"Ошибка: {details}"
            )
        return details

    async def send_code(self, admin_id: int, phone: str) -> None:
        await self.cleanup(admin_id)
        login_id = str(int(time.time() * 1000))
        temp_base = temp_session_base_path(admin_id, login_id)
        # A country is selected only after a manual login is complete.
        proxy_settings = self._load_login_proxy()

        client = None
        metadata = normalize_account_metadata(configured_profile(self.settings),
                                              Path(f"{temp_base}.session").name, settings=self.settings)
        try:
            client = self._build_client(temp_base, proxy_settings, metadata)
            await self._connect_with_backoff(client, max_retries=2)
            sent = await self._run_once(client.send_code_request(phone))
        except asyncio.CancelledError:
            if client is not None:
                await close_session_client(client)
            self._cleanup_temp_files(temp_base)
            raise
        except (RuntimeError, ValueError, OSError, ConnectionError, EOFError, asyncio.IncompleteReadError, asyncio.TimeoutError) as e:
            if client is not None:
                try:
                    await close_session_client(client)
                except Exception:
                    pass
            self._cleanup_temp_files(temp_base)
            if proxy_settings:
                logger.warning("Ошибка подключения через заданный прокси: %s", e)
                raise RuntimeError(self._format_login_error(e, proxy_settings)) from e
            raise
        except Exception as e:
            if client is not None:
                try:
                    await close_session_client(client)
                except Exception:
                    pass
            self._cleanup_temp_files(temp_base)
            raise RuntimeError(self._format_login_error(e, proxy_settings)) from e

        self.active[admin_id] = ActiveLogin(
            login_id=login_id,
            phone=phone,
            temp_session_base=temp_base,
            client=client,
            phone_code_hash=sent.phone_code_hash,
            proxy_settings=proxy_settings,
            metadata=metadata,
        )

    def get(self, admin_id: int) -> ActiveLogin:
        flow = self.active.get(admin_id)
        if not flow:
            raise LoginExpiredError("Сессия логина истекла. Начни добавление заново.")
        return flow

    async def submit_code(self, admin_id: int, code: str):
        flow = self.get(admin_id)
        try:
            async def sign_in():
                await flow.client.sign_in(phone=flow.phone, code=code, phone_code_hash=flow.phone_code_hash)
                me = await flow.client.get_me()
                return me
            
            me = await self._run_once(sign_in())
            return {"ok": True, "need_password": False, "me": me}
        except SessionPasswordNeededError:
            return {"ok": True, "need_password": True, "me": None}
        except PhoneCodeInvalidError:
            return {"ok": False, "reason": "invalid_code"}
        except Exception as exc:
            raise RuntimeError(self._format_login_error(exc, flow.proxy_settings)) from exc

    async def submit_password(self, admin_id: int, password: str):
        flow = self.get(admin_id)
        
        async def sign_with_password():
            await flow.client.sign_in(password=password)
            me = await flow.client.get_me()
            return me
        
        try:
            me = await self._run_once(sign_with_password())
        except Exception as exc:
            raise RuntimeError(self._format_login_error(exc, flow.proxy_settings)) from exc
        flow.password_used = password
        return me

    async def finalize_product_session(self, admin_id: int, product_id: int) -> Path:
        flow = self.get(admin_id)
        final_base = product_session_base_path(product_id)
        final_session = Path(f"{final_base}.session")
        source_session = Path(f"{flow.temp_session_base}.session")
        if not source_session.exists():
            raise RuntimeError("Файл сессии не найден после логина.")
        try:
            await close_session_client(flow.client)
        except Exception:
            pass
        final_session.parent.mkdir(parents=True, exist_ok=True)
        if final_session.exists():
            final_session.unlink()
        shutil.copy2(source_session, final_session)
        metadata = dict(flow.metadata or {})
        metadata.update(session_file=final_session.name, phone=flow.phone)
        final_session.with_suffix(".json").write_text(
            json.dumps(normalize_account_metadata(metadata, final_session.name, settings=self.settings),
                       ensure_ascii=False, indent=2), encoding="utf-8")
        for suffix in (".session", ".session-journal", ".session-wal", ".session-shm"):
            path = Path(f"{flow.temp_session_base}{suffix}")
            if path.exists():
                try:
                    path.unlink()
                except Exception:
                    pass
        self.active.pop(admin_id, None)
        return final_session

    @serialized_session(allow_handed_off=True)
    async def fetch_code_from_telegram(self, product_id: int) -> str:
        """Aurora code-reader contract: connect, read 30 messages, disconnect."""
        session_path = await self._get_product_session_path(product_id)
        if not session_path or not Path(session_path).exists():
            raise RuntimeError("Сессия товара не найдена. Обратитесь к администратору.")
        proxy_settings = await self._load_product_proxy(product_id)
        # The source UI gives the whole operation 60 seconds, including retries.
        async with asyncio.timeout(60):
            for attempt in range(3):
                client = self._build_client(Path(session_path), proxy_settings, read_only=True)
                try:
                    await self._connect_with_backoff(client, max_retries=1)
                except (OSError, ConnectionError, EOFError, asyncio.IncompleteReadError, asyncio.TimeoutError) as exc:
                    await close_session_client(client)
                    if attempt == 2:
                        raise RuntimeError("Не удалось подключиться к Telegram.") from exc
                    logger.warning("Code reader connect retry | product=%s | attempt=%s | error_type=%s",
                                   product_id, attempt + 1, type(exc).__name__)
                    await asyncio.sleep(5)
                    continue
                except BaseException:
                    await close_session_client(client)
                    raise
                try:
                    # Same sender, history limit, order and regex as Aurora.
                    # Do not add profile/entity/security probes to this operation.
                    messages = await client.get_messages(777000, limit=30)
                    for message in messages:
                        text = getattr(message, 'raw_text', '') or getattr(message, 'message', '') or ''
                        match = re.search(r'(?<!\d)(\d{5,6})(?!\d)', text)
                        if match:
                            logger.info("Telegram login code fetched | product=%s", product_id)
                            return match.group(1)
                    raise RuntimeError("Код пока не найден. Запросите вход и повторите получение кода.")
                finally:
                    await close_session_client(client)

    @serialized_session()
    async def detect_buyer_login(self, product_id: int, since: str | None) -> dict:
        """Detect buyer login by checking for new active sessions in account.
        
        Uses GetAuthorizationsRequest API to get sessions with creation dates,
        filters for sessions created after deal start (sold_at).
        More reliable than message text search.
        """
        session_path = await self._get_product_session_path(product_id)
        if not session_path or not Path(session_path).exists():
            return {"confirmed": False, "error": "Сессия товара не найдена"}

        proxy_settings = await self._load_product_proxy(product_id)
        client = self._build_client(Path(session_path), proxy_settings)
        
        # Ищем входы ПОСЛЕ момента начала сделки (sold_at)
        # Используем sold_at как границу поиска - сессия должна быть создана ПОСЛЕ этого времени
        search_since_dt = self._parse_dt(since)
        logger.info(f"[product={product_id}] === ПРОВЕРКА СЕССИЙ В АККАУНТЕ ===")
        logger.info(f"[product={product_id}] Ищу НОВЫЕ сессии, созданные ПОСЛЕ: {search_since_dt.isoformat()} (sold_at={since})")

        try:
            await self._connect_with_backoff(client, max_retries=1)
            if not await self._run_once(client.is_user_authorized()):
                return {"confirmed": False, "error": "Сессия товара недействительна"}

            # Get all active sessions using GetAuthorizationsRequest API
            auth_request = GetAuthorizationsRequest()
            result = await client(auth_request)
            
            sessions_total = len(result.authorizations) if hasattr(result, 'authorizations') else 0
            logger.info(f"[product={product_id}] Всего сессий в аккаунте: {sessions_total}")
            
            for idx, session in enumerate(result.authorizations, 1):
                session_date = session.date_created
                
                # Ensure session_date is timezone-aware (UTC)
                if hasattr(session_date, 'astimezone'):
                    session_date = session_date.astimezone(timezone.utc)
                elif session_date.tzinfo is None:
                    session_date = session_date.replace(tzinfo=timezone.utc)
                
                device_info = getattr(session, 'device_model', 'unknown')
                app_name = getattr(session, 'app_name', 'unknown')
                
                logger.info(f"[product={product_id}] Сессия #{idx}: created={session_date.isoformat()} | device={device_info} | app={app_name}")
                
                # Check if session was created STRICTLY AFTER deal start
                if session_date > search_since_dt:
                    logger.info(f"[product={product_id}] ✅✅✅ НАЙДЕНА НОВАЯ СЕССИЯ!")
                    logger.info(f"[product={product_id}] Время создания: {session_date.isoformat()} > {search_since_dt.isoformat()}")
                    return {
                        "confirmed": True,
                        "session_date": session_date.isoformat(timespec="seconds"),
                        "device": f"{device_info}",
                    }
                else:
                    logger.info(f"[product={product_id}] Сессия #{idx}: ❌ СТАРАЯ - {session_date.isoformat()} <= {search_since_dt.isoformat()}")
            
            logger.warning(f"[product={product_id}] === НОВАЯ СЕССИЯ НЕ НАЙДЕНА ===")
            logger.warning(f"[product={product_id}] Проверено {sessions_total} сессий, ни одна не соответствует критериям")
            logger.warning(f"[product={product_id}] Нужно найти сессию, созданную ПОСЛЕ: {search_since_dt.isoformat()}")
            return {"confirmed": False, "error": "Новая сессия в аккаунте не обнаружена"}
        except Exception as e:
            logger.exception(f"[product={product_id}] Ошибка при проверке сессий: {e}")
            return {"confirmed": False, "error": str(e) or type(e).__name__}
        finally:
            try:
                await close_session_client(client)
            except Exception:
                pass

    @serialized_session()
    async def clean_product_dialogs(
        self,
        product_id: int,
        *,
        max_dialogs: int = 40,
        delay_seconds: float = 2.5,
    ) -> dict:
        """Delete product account dialogs carefully, with throttling."""
        session_path = await self._get_product_session_path(product_id)
        if not session_path or not Path(session_path).exists():
            return {"ok": False, "error": "Сессия товара не найдена"}

        proxy_settings = await self._load_product_proxy(product_id)
        client = self._build_client(Path(session_path), proxy_settings)
        deleted = 0
        skipped = 0
        failed = 0
        scanned = 0
        flood_wait = 0
        try:
            await self._connect_with_backoff(client, max_retries=1)
            if not await self._run_once(client.is_user_authorized()):
                return {"ok": False, "error": "Сессия не авторизована"}

            async for dialog in client.iter_dialogs(limit=200):
                if deleted >= max_dialogs:
                    break
                scanned += 1
                entity = dialog.entity
                entity_id = getattr(entity, "id", None)
                username = (getattr(entity, "username", "") or "").lower()
                title = (getattr(dialog, "name", "") or "").lower()

                if entity_id == 777000 or username == "telegram" or title == "telegram":
                    skipped += 1
                    continue

                try:
                    await client.delete_dialog(entity, revoke=False)
                    deleted += 1
                except FloodWaitError as exc:
                    flood_wait = int(getattr(exc, "seconds", 0) or 0)
                    if flood_wait > 60:
                        break
                    await asyncio.sleep(flood_wait + 2)
                except Exception:
                    failed += 1
                    logger.warning("Could not delete dialog for product #%s", product_id, exc_info=True)

                await asyncio.sleep(delay_seconds)

            return {
                "ok": True,
                "scanned": scanned,
                "deleted": deleted,
                "skipped": skipped,
                "failed": failed,
                "limit": max_dialogs,
                "flood_wait": flood_wait,
            }
        except Exception as e:
            return {"ok": False, "error": str(e)}
        finally:
            try:
                await close_session_client(client)
            except Exception:
                pass

    async def verify_account_alive(self, product_id: int, *, force: bool = True) -> dict:
        return await self.checker.check_product(product_id, force=force)

    async def verify_session_file_alive(self, session_path, metadata=None, proxy_settings=None) -> dict:
        if metadata is None and not Path(session_path).with_suffix('.json').is_file():
            from .check_results import outcome
            return outcome('unknown', 'MISSING_METADATA',
                           'Не найден соответствующий JSON. Загрузите сопоставленную пару session + JSON; подключение отменено.')
        return await self.checker.check_file(session_path, metadata, proxy_settings)

    async def _connect_probe_client(self, session_file, proxy, metadata):
        for attempt in range(3):
            client = self._build_client(session_file, proxy, metadata, read_only=True)
            try:
                await self._connect_with_backoff(client, max_retries=1)
                return client
            except (OSError, ConnectionError, EOFError, asyncio.TimeoutError) as exc:
                await close_session_client(client)
                if attempt == 2:
                    raise
                logger.warning('Account probe connect retry | attempt=%s/3 error_type=%s',
                               attempt + 1, type(exc).__name__)
                await asyncio.sleep(5)

    @serialized_session(raw_path=True)
    async def _probe_session_file(self, session_path, metadata=None, proxy_settings=None, *, ownership=None):
        from .check_results import outcome
        from .check_store import still_owned
        session_file = Path(session_path)
        if ownership and not await still_owned(*ownership, session_file):
            return outcome('unknown', 'STALE_RESULT', 'Владение проверкой утрачено; подключение отменено.')
        if not session_file.exists():
            raise FileNotFoundError("Session file missing")
        from .session_handoff import authorization_id
        from .check_store import session_retry
        retry = await session_retry(authorization_id(session_file))
        if retry:
            result = outcome('temporary_error', retry['error_code'], 'Проверка отложена до разрешённого времени.')
            result['retry_at'] = retry['next_check_at']
            return result
        proxy = self._load_login_proxy() if proxy_settings is None else normalize_proxy_settings(proxy_settings)
        stage = 'подключение'
        try:
            client = await self._connect_probe_client(session_file, proxy, metadata)
            # is_user_authorized catches every RPCError in Telethon, including
            # temporary failures. get_me only converts UnauthorizedError to None.
            stage = 'чтение профиля'
            me = await self._run_once(client.get_me())
            if me is None:
                return outcome('unauthorized', 'AUTHORIZATION_LOST', 'Авторизация сессии отсутствует.')
            self._validate_metadata_identity(client, me)
            stage = 'проверка заморозки'
            security = await self._inspect_account_security(client)
            if security.get('frozen'):
                return outcome('restricted', 'ACCOUNT_FROZEN', 'Telegram подтвердил заморозку аккаунта.',
                               freeze_since=security.get('freeze_since'), freeze_until=security.get('freeze_until'))
            return outcome('authorized', user_id=me.id, phone=me.phone, username=me.username or '',
                           first_name=me.first_name or 'User', twofa_enabled=security.get('twofa_enabled'))
        except FloodWaitError as exc:
            from .check_results import classify_error
            from .check_store import save_session_retry
            result = classify_error(exc)
            await save_session_retry(authorization_id(session_file), result)
            return result

        except (OSError, ConnectionError, EOFError, asyncio.TimeoutError) as exc:
            from .check_results import classify_error
            result = classify_error(exc)
            result['error'] += f' Этап: {stage}. Повторите проверку через 30 секунд.'
            logger.warning('Account probe transport failure | stage=%s error_type=%s', stage, type(exc).__name__)
            return result

    @staticmethod
    def _is_frozen_account_error(exc: Exception) -> bool:
        """Telegram's two server-side markers for an account in frozen mode."""
        error_text = " ".join(
            part for part in (str(getattr(exc, "message", "") or ""), str(exc), type(exc).__name__) if part
        ).upper()
        compact_error = re.sub(r"[^A-Z]", "", error_text)
        markers = ("FROZEN_METHOD_INVALID", "FROZEN_PARTICIPANT_MISSING")
        return any(marker in error_text for marker in markers) or any(
            marker.replace("_", "") in compact_error for marker in markers
        )

    @staticmethod
    def _format_freeze_date(value: object) -> str:
        try:
            timestamp = int(value or 0)
        except (TypeError, ValueError):
            return "неизвестно"
        if timestamp <= 0:
            return "неизвестно"
        return datetime.fromtimestamp(timestamp, tz=timezone.utc).strftime("%d.%m.%Y %H:%M UTC")

    @classmethod
    def _telegram_json_to_native(cls, value):
        """Convert Telethon's JSONValue objects returned by help.getAppConfig."""
        if isinstance(value, dict):
            return {str(key): cls._telegram_json_to_native(item) for key, item in value.items()}
        if isinstance(value, list):
            if all(hasattr(item, "key") and hasattr(item, "value") for item in value):
                return {str(item.key): cls._telegram_json_to_native(item.value) for item in value}
            return [cls._telegram_json_to_native(item) for item in value]
        if hasattr(value, "value"):
            return cls._telegram_json_to_native(value.value)
        return value

    async def _inspect_account_security(self, client) -> dict:
        """Aurora validator's freeze check: one help.getAppConfig(hash=0)."""
        try:
            app_config = await self._run_once(client(GetAppConfigRequest(hash=0)))
        except Exception as exc:
            if self._is_frozen_account_error(exc):
                return self._frozen_details_from_config({})
            raise
        config = self._telegram_json_to_native(getattr(app_config, 'config', {}))
        if isinstance(config, dict) and config.get('freeze_since_date'):
            return self._frozen_details_from_config(config)
        return {'frozen': False, 'twofa_enabled': None}

    def _frozen_details_from_config(self, config: dict) -> dict:
        since = config.get("freeze_since_date")
        until = config.get("freeze_until_date")
        appeal_url = str(config.get("freeze_appeal_url") or "").strip()
        details = f"Аккаунт заморожен Telegram с {self._format_freeze_date(since)}"
        if until:
            details += f"; удаление запланировано на {self._format_freeze_date(until)}"
        if appeal_url:
            details += ". Подайте апелляцию через Telegram."
        return {
            "twofa_enabled": None,
            "frozen": True,
            "freeze_since": since,
            "freeze_until": until,
            "error": details,
        }

    @serialized_session()
    async def terminate_other_sessions(self, product_id: int) -> dict:
        """Terminate all active authorizations except the server session itself."""
        session_path = await self._get_product_session_path(product_id)
        if not session_path or not Path(session_path).exists():
            return {"ok": False, "error": "Сессия товара не найдена"}

        proxy_settings = await self._load_product_proxy(product_id)
        client = self._build_client(Path(session_path), proxy_settings)
        try:
            await self._connect_with_backoff(client, max_retries=1)
            if not await self._run_once(client.is_user_authorized()):
                return {"ok": False, "error": "Сессия не авторизована"}

            result = await self._run_once(client(GetAuthorizationsRequest()))
            authorizations = getattr(result, "authorizations", []) or []
            total = len(authorizations)
            current = 0
            terminated = 0
            failed = 0
            for authorization in authorizations:
                if getattr(authorization, "current", False):
                    current += 1
                    continue
                auth_hash = getattr(authorization, "hash", None)
                if auth_hash is None:
                    failed += 1
                    continue
                try:
                    await self._run_once(client(ResetAuthorizationRequest(hash=auth_hash)))
                    terminated += 1
                    await asyncio.sleep(1)
                except Exception:
                    failed += 1
                    logger.warning("Could not terminate authorization for product #%s", product_id, exc_info=True)

            return {"ok": True, "total": total, "current": current, "terminated": terminated, "failed": failed}
        except Exception as e:
            return {"ok": False, "error": str(e)}
        finally:
            try:
                await close_session_client(client)
            except Exception:
                pass
