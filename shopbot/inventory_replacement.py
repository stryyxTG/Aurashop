"""Retire matching stock inside the new product's insertion transaction."""
import re


async def retire_matching_stock(db, *, phone, telegram_id, session_path):
    digits = re.sub(r"\D", "", phone or "")
    phone_sql = "REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(TRIM(phone), '+', ''), ' ', ''), '-', ''), '(', ''), ')', '')"
    conditions, args = [], []
    if digits:
        conditions.append(f"{phone_sql} = ?")
        args.append(digits)
    if telegram_id:
        conditions.append("telegram_id = ?")
        args.append(int(telegram_id))
    if not conditions:
        raise ValueError("Замена невозможна: не установлен номер или Telegram ID.")
    async with db.execute(
        f"SELECT * FROM products WHERE status != 'removed' AND ({' OR '.join(conditions)})", args
    ) as cursor:
        existing = await cursor.fetchall()
    from .check_store import check_is_busy
    for product in existing:
        if product['status'] != 'available' or product['sold_to'] is not None or product['sold_at']:
            raise ValueError(f"Замена отменена: товар #{product['product_id']} уже продан или занят.")
        if product['session_path'] == session_path:
            raise ValueError("Замена требует отдельного загруженного файла сессии.")
        if await check_is_busy(db, product['product_id']):
            raise ValueError(f"Замена отменена: товар #{product['product_id']} сейчас проверяется.")
        async with db.execute("SELECT 1 FROM purchases WHERE product_id = ? LIMIT 1", (product['product_id'],)) as cursor:
            if await cursor.fetchone():
                raise ValueError(f"Замена отменена: у товара #{product['product_id']} есть покупатель.")
    for product in existing:
        await db.execute("DELETE FROM cart_items WHERE product_id = ?", (product['product_id'],))
        await db.execute("UPDATE products SET status = 'removed' WHERE product_id = ?", (product['product_id'],))
