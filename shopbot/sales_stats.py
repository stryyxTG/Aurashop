"""Sales reporting; never changes balances or the legacy revenue-reset counter."""
from datetime import datetime, timedelta, timezone
import html

from .db import get_db_conn

REPORT_TZ = timezone(timedelta(hours=3))
PERIODS = {"today": "Сегодня", "week": "7 дней", "month": "Этот месяц", "all": "Всё время"}


def period_start(period, now):
    day = now.astimezone(REPORT_TZ).replace(hour=0, minute=0, second=0, microsecond=0)
    if period == "today":
        return day
    if period == "week":
        return day - timedelta(days=6)
    if period == "month":
        return day.replace(day=1)
    return None


async def get_sales_report(period="today", now=None, *, excluded_account_buyers=()):
    if period not in PERIODS:
        raise ValueError("Unknown reporting period")
    now = now or datetime.now(timezone.utc)
    start = period_start(period, now)
    params = (start.isoformat() if start else None, now.isoformat())
    excluded_ids = tuple(sorted({int(user_id) for user_id in excluded_account_buyers}))
    account_filter = (
        " AND p.user_id NOT IN (" + ",".join("?" for _ in excluded_ids) + ")"
        if excluded_ids else ""
    )
    # One shared ledger keeps category totals and distinct buyer/order counts consistent.
    ledger = f"""
        WITH sales AS (
            SELECT 'accounts' AS category, p.user_id, p.price AS amount, 1 AS quantity,
                   'account:' || COALESCE(NULLIF(p.batch_id, ''), 'single:' || p.purchase_id) AS order_key,
                   p.created_at AS sale_at, p.title AS label
            FROM account_sales p
            WHERE p.refunded = 0
            {account_filter}
            UNION ALL
            SELECT service_type, user_id, amount, quantity, 'service:' || order_id,
                   COALESCE(reviewed_at, created_at), service_label
            FROM service_orders
            WHERE status = 'delivered' AND service_type IN ('stars', 'premium')
        ), selected AS (
            SELECT * FROM sales
            WHERE (? IS NULL OR julianday(sale_at) >= julianday(?))
              AND julianday(sale_at) <= julianday(?)
        )
    """
    query_params = (*excluded_ids, params[0], *params)
    async with get_db_conn() as db:
        await db.execute("BEGIN")
        async with db.execute(ledger + """
            SELECT category, COUNT(*) AS count, SUM(quantity) AS quantity,
                   SUM(amount) AS revenue, COUNT(DISTINCT order_key) AS orders,
                   COUNT(DISTINCT user_id) AS buyers
            FROM selected GROUP BY category
        """, query_params) as cursor:
            categories = {row["category"]: dict(row) for row in await cursor.fetchall()}
        async with db.execute(ledger + """
            SELECT COUNT(DISTINCT order_key) AS orders, COUNT(DISTINCT user_id) AS buyers,
                   COALESCE(SUM(amount), 0) AS revenue FROM selected
        """, query_params) as cursor:
            total = dict(await cursor.fetchone())
        async with db.execute(ledger + """
            SELECT label, COUNT(*) AS count, SUM(amount) AS revenue FROM selected
            WHERE category = 'accounts' GROUP BY label
            ORDER BY revenue DESC, count DESC, label LIMIT 3
        """, query_params) as cursor:
            top = [dict(row) for row in await cursor.fetchall()]
        async with db.execute("SELECT COUNT(*) FROM products WHERE status = 'available'") as cursor:
            stock = (await cursor.fetchone())[0]
    return dict(period=period, start=start, now=now, categories=categories, total=total, top=top, stock=stock)


def render_sales_report(report):
    def money(value):
        return f"${float(value):,.2f}".replace(",", " ")

    total = report["total"]
    start = report["start"]
    end = report["now"].astimezone(REPORT_TZ)
    dates = f"{start:%d.%m.%Y} — {end:%d.%m.%Y %H:%M}" if start else f"по {end:%d.%m.%Y %H:%M}"
    lines = [
        "📊 <b>Продажи магазина</b>",
        f"<b>{PERIODS[report['period']]}</b> · {dates} МСК", "",
        f"💰 Выручка: <b>{money(total['revenue'])}</b>",
        f"Заказов: <b>{total['orders']}</b> · Покупателей: <b>{total['buyers']}</b>",
        f"Средний чек: <b>{money(total['revenue'] / total['orders'] if total['orders'] else 0)}</b>",
    ]
    for category, title, unit in (("accounts", "👤 Аккаунты", "аккаунтов"),
                                  ("stars", "⭐ Telegram Stars", "звёзд"),
                                  ("premium", "💎 Telegram Premium", "месяцев подписки")):
        row = report["categories"].get(category, {})
        lines.extend(["", f"<b>{title}</b>",
                      f"Выручка: <b>{money(row.get('revenue', 0))}</b>",
                      f"Заказов: <b>{row.get('orders', 0)}</b> · Покупателей: <b>{row.get('buyers', 0)}</b>",
                      f"Продано {unit}: <b>{row.get('quantity', 0):,}</b>".replace(",", " ")])
    if report["top"]:
        lines.extend(["", "🏆 <b>Топ аккаунтов по выручке</b>"])
        for index, row in enumerate(report["top"], 1):
            lines.append(f"{index}. {html.escape(str(row['label'])[:70])} · {row['count']} шт. · {money(row['revenue'])}")
    lines.extend(["", f"📦 Сейчас на складе: <b>{report['stock']}</b>",
                  "<i>Суммы в USD. Покупки аккаунтов админами исключены. Корзина считается одним заказом. Stars/Premium — только выданные заказы. "
                  "Периоды считаются по МСК; сброс счётчика выручки не влияет на этот отчёт.</i>"])
    return "\n".join(lines)
