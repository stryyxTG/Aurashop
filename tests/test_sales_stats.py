import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from shopbot.db import get_db_conn, init_db
from shopbot.sales_stats import get_sales_report, render_sales_report
from shopbot.sales_ledger import init_sales_ledger, refund_account_sale


class SalesReportTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db_patch = patch("shopbot.db.DB_PATH", Path(self.tmp.name) / "test.sqlite")
        self.db_patch.start()
        self.addCleanup(self.db_patch.stop)
        self.now = datetime(2026, 10, 31, 12, tzinfo=timezone.utc)
        async with get_db_conn() as db:
            await db.executescript("""
                CREATE TABLE app_meta(key TEXT PRIMARY KEY, value TEXT);
                CREATE TABLE balance_events(user_id INTEGER, kind TEXT, note TEXT, created_at TEXT);
                INSERT INTO balance_events VALUES
                    (20, 'refund', 'Возврат за товар #3 (таймаут входа)', '2026-10-31T01:00:00+00:00');
                CREATE TABLE products(product_id INTEGER, title TEXT, status TEXT);
                CREATE TABLE purchases(purchase_id INTEGER, product_id INTEGER, user_id INTEGER,
                                       price REAL, batch_id TEXT, created_at TEXT);
                CREATE TABLE service_orders(order_id INTEGER, user_id INTEGER, service_type TEXT,
                    amount REAL, quantity INTEGER, status TEXT, created_at TEXT,
                    reviewed_at TEXT, service_label TEXT);
                INSERT INTO products VALUES (1, '<Russia>', 'sold'), (2, '<Russia>', 'sold'),
                    (3, 'Refunded', 'available'), (4, 'Old', 'sold');
                INSERT INTO purchases VALUES
                    (1, 1, 10, 5, 'cart', '2026-10-30T21:00:00+00:00'),
                    (2, 2, 10, 7, 'cart', '2026-10-31T00:00:00+00:00'),
                    (3, 3, 20, 100, NULL, '2026-10-31T00:00:00+00:00'),
                    (4, 4, 30, 20, NULL, '2026-10-01T00:00:00+00:00');
                INSERT INTO service_orders VALUES
                    (1, 10, 'stars', 3, 50, 'delivered', '2026-10-30', '2026-10-31', 'Stars'),
                    (2, 20, 'premium', 10, 3, 'delivered', '2026-10-31', NULL, 'Premium'),
                    (3, 20, 'stars', 500, 10000, 'rejected', '2026-10-31', NULL, 'Stars'),
                    (4, 20, 'premium', 500, 12, 'pending', '2026-10-31', NULL, 'Premium');
            """)
            await init_sales_ledger(db)
            await db.commit()

    async def test_totals_batch_buyers_and_delivered_only(self):
        report = await get_sales_report("today", self.now)
        self.assertEqual(report["total"], {"orders": 3, "buyers": 2, "revenue": 25})
        self.assertEqual(report["categories"]["accounts"]["quantity"], 2)
        self.assertEqual(report["categories"]["stars"]["quantity"], 50)
        self.assertEqual(report["categories"]["premium"]["quantity"], 3)
        self.assertIn("&lt;Russia&gt;", render_sales_report(report))

    async def test_periods(self):
        for period, revenue in (("week", 25), ("month", 45), ("all", 45)):
            report = await get_sales_report(period, self.now)
            self.assertEqual(report["total"]["revenue"], revenue)
        report = await get_sales_report("today", datetime(2026, 11, 2, tzinfo=timezone.utc))
        self.assertEqual(report["total"]["revenue"], 0)
        self.assertIn("$0.00", render_sales_report(report))

    async def test_inventory_removal_does_not_remove_sales(self):
        async with get_db_conn() as db:
            await db.execute("UPDATE products SET status = 'removed'")
            await db.execute("DELETE FROM purchases")
            await db.execute("DELETE FROM products")
            await init_sales_ledger(db)
            await db.commit()
        report = await get_sales_report("all", self.now)
        self.assertEqual(report["total"]["revenue"], 45)
        self.assertEqual(report["categories"]["accounts"]["quantity"], 3)

    async def test_refund_and_resale_count_only_new_sale(self):
        async with get_db_conn() as db:
            await refund_account_sale(db, 1, 10)
            await db.execute("INSERT INTO purchases VALUES (5, 1, 40, 8, 'new', '2026-10-31T02:00:00+00:00')")
            await init_sales_ledger(db)
            await db.commit()
        report = await get_sales_report("today", self.now)
        self.assertEqual(report["total"]["revenue"], 28)
        self.assertEqual(report["categories"]["accounts"]["quantity"], 2)

    async def test_admin_account_purchases_excluded_in_every_period(self):
        for period in ("today", "week", "month", "all"):
            report = await get_sales_report(period, self.now, excluded_account_buyers={10, 30})
            self.assertNotIn("accounts", report["categories"])
            self.assertEqual(report["total"], {"orders": 2, "buyers": 2, "revenue": 13})
            self.assertEqual(report["top"], [])
            self.assertEqual(report["stock"], 1)
            self.assertEqual(report["categories"]["stars"]["quantity"], 50)


class SalesMigrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_full_database_initialization_is_repeatable(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch("shopbot.db.DB_PATH", Path(tmp) / "full.sqlite"):
                await init_db()
                await init_db()
                report = await get_sales_report("all")
                self.assertEqual(report["total"]["revenue"], 0)


if __name__ == "__main__":
    unittest.main()
