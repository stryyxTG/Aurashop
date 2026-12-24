"""Serialize access to SQLite sessions and close even offline clients."""
import asyncio
from contextvars import ContextVar
from functools import wraps
import logging
import os
import errno
import hashlib
import time
from pathlib import Path
from weakref import WeakValueDictionary

logger = logging.getLogger(__name__)
_locks = WeakValueDictionary()
_clients = ContextVar("session_operation_clients", default=None)


class SessionLock:
    """One connection per authorization, across tasks and worker processes."""
    def __init__(self, key):
        self._local = asyncio.Lock()
        self._key = hashlib.sha256(key.encode()).hexdigest()
        self._file = None

    def locked(self):
        return self._local.locked()

    async def __aenter__(self):
        await asyncio.wait_for(self._local.acquire(), timeout=10)
        try:
            from .paths import RUNTIME_DIR
            folder = RUNTIME_DIR / "session_locks"
            folder.mkdir(parents=True, exist_ok=True)
            self._file = (folder / (self._key + '.lock')).open('a+b')
            self._file.seek(0, 2)
            if self._file.tell() == 0:
                self._file.write(b'0')
                self._file.flush()
            deadline = time.monotonic() + 10
            while True:
                try:
                    self._file.seek(0)
                    if os.name == 'nt':
                        import msvcrt
                        msvcrt.locking(self._file.fileno(), msvcrt.LK_NBLCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(self._file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    return self
                except OSError as exc:
                    if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                        raise
                    if time.monotonic() >= deadline:
                        raise TimeoutError("Session is in use by another worker") from None
                    await asyncio.sleep(0.1)
        except BaseException:
            if self._file:
                self._file.close()
                self._file = None
            self._local.release()
            raise

    async def __aexit__(self, *_):
        try:
            if self._file:
                self._file.seek(0)
                if os.name == 'nt':
                    import msvcrt
                    msvcrt.locking(self._file.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(self._file.fileno(), fcntl.LOCK_UN)
        finally:
            if self._file:
                self._file.close()
                self._file = None
            self._local.release()


def session_lock(path):
    path = Path(path)
    if not str(path).endswith(".session"):
        path = Path(str(path) + ".session")
    key = os.path.normcase(str(path.resolve()))
    if path.exists():
        from .session_handoff import authorization_id
        identity = authorization_id(path)
        if identity:
            key = "authorization:" + identity
    lock = _locks.get(key)
    if lock is None:
        lock = SessionLock(key)
        _locks[key] = lock
    return lock


def track_client(client):
    clients = _clients.get()
    if clients is not None:
        clients.append(client)
    return client


async def close_session_client(client):
    clients = _clients.get()
    if clients is not None:
        clients[:] = [item for item in clients if item is not client]
    try:
        await asyncio.wait_for(client.disconnect(), timeout=10)
    except Exception:
        logger.warning("Could not disconnect session client", exc_info=True)
    finally:
        # Telethon/OpenTele disconnect can return without closing an offline session.
        try:
            client.session.close()
        except Exception:
            logger.warning("Could not close SQLite session", exc_info=True)


def serialized_session(*, raw_path=False, allow_handed_off=False):
    def decorate(method):
        @wraps(method)
        async def wrapped(self, *args, **kwargs):
            target = args[0] if args else kwargs["session_path" if raw_path else "product_id"]
            path = target if raw_path else await self._get_product_session_path(target)
            if not path:
                return await method(self, *args, **kwargs)
            async with session_lock(path):
                if not allow_handed_off:
                    from .session_handoff import ensure_server_access
                    await ensure_server_access(path)
                clients = []
                token = _clients.set(clients)
                try:
                    return await method(self, *args, **kwargs)
                finally:
                    try:
                        for client in tuple(clients):
                            await close_session_client(client)
                    finally:
                        _clients.reset(token)
        return wrapped
    return decorate
