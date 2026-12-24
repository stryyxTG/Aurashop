"""Translate the original engine's DB names to the new inventory schema.

Temporary views preserve its original SQL without duplicating stock data.
"""
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import json
import aiosqlite
from ..config import load_settings

DB_PATH = load_settings().database_path


def utcnow():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


@asynccontextmanager
async def get_db_conn():
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    try:
        await db.execute('PRAGMA busy_timeout=30000')
        await db.execute('PRAGMA foreign_keys=ON')
        await db.executescript('''
            CREATE TEMP VIEW products AS SELECT a.*, a.id AS product_id,
                d.name AS title, d.price, d.description, c.name AS country
                FROM accounts a JOIN departments d ON d.id=a.department_id
                JOIN countries c ON c.id=d.country_id;
            CREATE TEMP VIEW purchases AS SELECT * FROM account_purchases;
            CREATE TEMP TRIGGER update_product_status INSTEAD OF UPDATE ON products BEGIN
                UPDATE accounts SET status=NEW.status, session_path=NEW.session_path WHERE id=OLD.product_id;
            END;
        ''')
        yield db
    finally:
        await db.close()


async def get_product(product_id):
    async with get_db_conn() as db:
        async with db.execute('SELECT * FROM products WHERE product_id=?', (product_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None


async def get_product_session_path(product_id):
    row = await get_product(product_id)
    return row['session_path'] if row else None


async def update_product_session_path(product_id, session_path):
    async with get_db_conn() as db:
        await db.execute('UPDATE accounts SET session_path=? WHERE id=?', (session_path, product_id))
        await db.commit()


async def get_product_country_proxy(product_id):
    async with get_db_conn() as db:
        async with db.execute('''SELECT c.proxy_json FROM accounts a JOIN departments d ON d.id=a.department_id
            JOIN countries c ON c.id=d.country_id WHERE a.id=?''', (product_id,)) as cursor:
            row = await cursor.fetchone()
            return json.loads(row[0]) if row and row[0] else None
