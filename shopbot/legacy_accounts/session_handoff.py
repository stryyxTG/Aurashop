"""Persist ownership transfer without recording Telegram authorization keys."""
import hashlib
from pathlib import Path
import sqlite3
from contextlib import closing


class SessionHandedOffError(RuntimeError):
    pass


def authorization_id(path):
    path = Path(path)
    if not str(path).endswith(".session"):
        path = Path(str(path) + ".session")
    if not path.exists():
        return None
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=5)) as db:
        row = db.execute("SELECT auth_key FROM sessions WHERE auth_key IS NOT NULL LIMIT 1").fetchone()
    return hashlib.sha256(bytes(row[0])).hexdigest() if row and row[0] else None


async def _ensure_table(db):
    await db.execute("""CREATE TABLE IF NOT EXISTS session_handoffs (
        authorization_id TEXT PRIMARY KEY, transferred_at TEXT NOT NULL
    )""")


async def ensure_server_access(path):
    from .db import get_db_conn
    identity = authorization_id(path)
    if not identity:
        return
    async with get_db_conn() as db:
        await _ensure_table(db)
        async with db.execute("SELECT 1 FROM session_handoffs WHERE authorization_id = ?", (identity,)) as cursor:
            if await cursor.fetchone():
                raise SessionHandedOffError("Авторизация передана покупателю. Подключение шопа отключено.")
        # Existing installations already have successful download timestamps.
        async with db.execute("""SELECT pr.session_path FROM products pr JOIN purchases p
            ON p.product_id = pr.product_id
            WHERE p.session_downloaded_at IS NOT NULL OR p.tdata_downloaded_at IS NOT NULL""") as cursor:
            paths = [row[0] for row in await cursor.fetchall()]
        for candidate in paths:
            try:
                candidate_id = authorization_id(candidate) if candidate else None
            except (sqlite3.Error, OSError):
                continue
            if candidate_id == identity:
                from .db import utcnow
                await db.execute("INSERT OR IGNORE INTO session_handoffs VALUES (?, ?)", (identity, utcnow()))
                await db.commit()
                raise SessionHandedOffError("Авторизация ранее выдана покупателю. Подключение шопа отключено.")


async def mark_handed_off(path):
    from .db import get_db_conn, utcnow
    from .session_access import session_lock
    async with session_lock(path):
        identity = authorization_id(path)
        if not identity:
            raise RuntimeError("Не удалось определить авторизацию перед выдачей файла.")
        async with get_db_conn() as db:
            await _ensure_table(db)
            await db.execute("INSERT OR IGNORE INTO session_handoffs VALUES (?, ?)", (identity, utcnow()))
            await db.commit()
