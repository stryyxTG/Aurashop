"""Short transactions for check ownership; never holds a transaction over network I/O."""
from datetime import datetime, timedelta, timezone
import uuid

from .db import get_db_conn


async def init_check_store(db):
    await db.executescript("""
        CREATE TABLE IF NOT EXISTS account_checks (
            product_id INTEGER PRIMARY KEY REFERENCES products(product_id) ON DELETE CASCADE,
            state TEXT NOT NULL DEFAULT 'unchecked',
            checked_at TEXT, last_authorized_at TEXT, next_check_at TEXT,
            error_code TEXT, version INTEGER NOT NULL DEFAULT 0,
            lease_owner TEXT, lease_until TEXT
        );
        CREATE TABLE IF NOT EXISTS session_check_backoff (
            authorization_id TEXT PRIMARY KEY, next_check_at TEXT NOT NULL, error_code TEXT
        );
        CREATE TRIGGER IF NOT EXISTS invalidate_account_check
        AFTER UPDATE OF status, session_path ON products
        WHEN NEW.status != OLD.status OR NEW.session_path != OLD.session_path
        BEGIN
            UPDATE account_checks SET version = version + 1,
                state = CASE WHEN NEW.status='available' THEN 'unknown' ELSE state END,
                lease_owner = NULL, lease_until = NULL,
                next_check_at = NULL
            WHERE product_id = NEW.product_id;
        END;
    """)


async def acquire_check(product_id, *, max_age=0, lease_seconds=150):
    now = datetime.now(timezone.utc)
    async with get_db_conn() as db:
        await db.execute("BEGIN IMMEDIATE")
        async with db.execute("SELECT * FROM products WHERE product_id = ?", (product_id,)) as cursor:
            product = await cursor.fetchone()
        if not product or product['status'] != 'available':
            return {"reason": "INVENTORY_UNAVAILABLE"}
        await db.execute("INSERT OR IGNORE INTO account_checks(product_id) VALUES (?)", (product_id,))
        async with db.execute("SELECT * FROM account_checks WHERE product_id = ?", (product_id,)) as cursor:
            check = dict(await cursor.fetchone())
        if check['lease_owner'] and check['lease_until'] and check['lease_until'] > now.isoformat():
            return {"reason": "CHECK_BUSY"}
        if check['next_check_at'] and check['next_check_at'] > now.isoformat():
            return {"reason": "RETRY_LATER", "retry_at": check['next_check_at']}
        if max_age and check['state'] == 'authorized' and check['checked_at'] and not check['lease_owner']:
            age = (now - datetime.fromisoformat(check['checked_at'])).total_seconds()
            if 0 <= age < max_age:
                return {"reason": "CACHED", "product": dict(product), "check": check}
        owner = uuid.uuid4().hex
        version = check['version'] + 1
        await db.execute("""UPDATE account_checks SET state='checking', version=?, lease_owner=?, lease_until=?
            WHERE product_id=?""", (version, owner, (now + timedelta(seconds=lease_seconds)).isoformat(), product_id))
        await db.commit()
        return {"reason": "ACQUIRED", "owner": owner, "version": version, "product": dict(product)}


async def record_import_check(product_id, session_path, result):
    """Carry a completed import check forward without replacing a newer check."""
    if result.get('check_state') != 'authorized' or not result.get('checked_at'):
        return False
    async with get_db_conn() as db:
        cursor = await db.execute("""INSERT INTO account_checks
            (product_id, state, checked_at, last_authorized_at)
            SELECT product_id, 'authorized', ?, ? FROM products
            WHERE product_id=? AND status='available' AND session_path=?
            ON CONFLICT(product_id) DO NOTHING""",
            (result['checked_at'], result['checked_at'], product_id, str(session_path)))
        await db.commit()
        return cursor.rowcount == 1


async def finish_check(product_id, owner, version, result):
    async with get_db_conn() as db:
        cursor = await db.execute("""UPDATE account_checks SET state=?, checked_at=?,
            last_authorized_at=CASE WHEN ?='authorized' THEN ? ELSE last_authorized_at END,
            next_check_at=?, error_code=?, lease_owner=NULL, lease_until=NULL
            WHERE product_id=? AND lease_owner=? AND version=?
            AND lease_until > ?
            AND EXISTS(SELECT 1 FROM products WHERE product_id=? AND status='available')""",
            (result['check_state'], result['checked_at'], result['check_state'], result['checked_at'],
             result.get('retry_at'), result.get('error_code'), product_id, owner, version,
             datetime.now(timezone.utc).isoformat(), product_id))
        await db.commit()
        return cursor.rowcount == 1


async def release_check(product_id, owner, version):
    async with get_db_conn() as db:
        await db.execute("""UPDATE account_checks SET state='unknown', error_code='CANCELLED',
            lease_owner=NULL, lease_until=NULL WHERE product_id=? AND lease_owner=? AND version=?""",
            (product_id, owner, version))
        await db.commit()


async def check_is_busy(db, product_id):
    async with db.execute("SELECT 1 FROM account_checks WHERE product_id=? AND lease_owner IS NOT NULL", (product_id,)) as cursor:
        return await cursor.fetchone() is not None


async def still_owned(product_id, owner, version, path):
    async with get_db_conn() as db:
        async with db.execute("""SELECT 1 FROM account_checks c JOIN products p USING(product_id)
            WHERE c.product_id=? AND c.lease_owner=? AND c.version=? AND c.lease_until>?
            AND p.status='available' AND p.session_path=?""",
            (product_id, owner, version, datetime.now(timezone.utc).isoformat(), str(path))) as cursor:
            return await cursor.fetchone() is not None


async def session_retry(identity):
    if not identity:
        return None
    async with get_db_conn() as db:
        async with db.execute("SELECT * FROM session_check_backoff WHERE authorization_id=? AND next_check_at>?",
                              (identity, datetime.now(timezone.utc).isoformat())) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None


async def save_session_retry(identity, result):
    if not identity:
        return
    async with get_db_conn() as db:
        if result.get('retry_at'):
            await db.execute("""INSERT INTO session_check_backoff VALUES (?,?,?)
                ON CONFLICT(authorization_id) DO UPDATE SET
                next_check_at=MAX(next_check_at, excluded.next_check_at), error_code=excluded.error_code""",
                (identity, result['retry_at'], result.get('error_code')))
        elif result['check_state'] == 'authorized':
            await db.execute("DELETE FROM session_check_backoff WHERE authorization_id=?", (identity,))
        await db.commit()
