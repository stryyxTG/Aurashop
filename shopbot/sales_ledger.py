"""Permanent snapshots of account sales, independent of inventory cleanup."""


async def init_sales_ledger(db):
    await db.executescript("""
        CREATE TABLE IF NOT EXISTS account_sales (
            purchase_id INTEGER PRIMARY KEY,
            product_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            price REAL NOT NULL,
            batch_id TEXT,
            created_at TEXT NOT NULL,
            title TEXT NOT NULL,
            refunded INTEGER NOT NULL DEFAULT 0
        );
        CREATE INDEX IF NOT EXISTS account_sales_date ON account_sales(created_at);
        CREATE TRIGGER IF NOT EXISTS record_account_sale
        AFTER INSERT ON purchases BEGIN
            INSERT INTO account_sales
                (purchase_id, product_id, user_id, price, batch_id, created_at, title)
            SELECT NEW.purchase_id, NEW.product_id, NEW.user_id, NEW.price,
                   NEW.batch_id, NEW.created_at, title
            FROM products WHERE product_id = NEW.product_id;
        END;
    """)
    # Backfill only once: deleting/resetting old history must not rewrite snapshots.
    async with db.execute("SELECT value FROM app_meta WHERE key = 'sales_ledger_initialized'") as cursor:
        if await cursor.fetchone():
            return
    await db.execute("""
        INSERT OR IGNORE INTO account_sales
            (purchase_id, product_id, user_id, price, batch_id, created_at, title, refunded)
        SELECT p.purchase_id, p.product_id, p.user_id, p.price, p.batch_id, p.created_at,
               pr.title,
               EXISTS (
                   SELECT 1 FROM balance_events e
                   WHERE e.kind = 'refund' AND e.user_id = p.user_id
                     AND e.note LIKE 'Возврат за товар #' || p.product_id || ' (%'
                     AND julianday(e.created_at) >= julianday(p.created_at)
                     AND NOT EXISTS (
                         SELECT 1 FROM purchases newer
                         WHERE newer.product_id = p.product_id
                           AND newer.purchase_id > p.purchase_id
                           AND julianday(newer.created_at) <= julianday(e.created_at)
                     )
               )
        FROM purchases p JOIN products pr ON pr.product_id = p.product_id
    """)
    await db.execute("INSERT INTO app_meta(key, value) VALUES ('sales_ledger_initialized', '1')")


async def refund_account_sale(db, product_id, buyer_id):
    await db.execute("""
        UPDATE account_sales SET refunded = 1
        WHERE purchase_id = (
            SELECT MAX(purchase_id) FROM account_sales
            WHERE product_id = ? AND user_id = ?
        )
    """, (product_id, buyer_id))
