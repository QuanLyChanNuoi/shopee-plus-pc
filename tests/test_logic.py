#!/usr/bin/env python3
"""Kiểm thử logic (không cần màn hình): DB, CSV, mẫu tin, lịch đẩy, sao lưu.

Chạy: python3 -m unittest discover -s tests -v
"""
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from shopee_plus_free import (  # noqa: E402
    Store, format_money, message_template, next_bump_time, parse_datetime,
    parse_money, review_reply,
)


class LogicTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / "test.db")

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_money_and_datetime(self):
        self.assertEqual(format_money(1234567), "1.234.567₫")
        self.assertEqual(parse_money("99.000₫"), 99000)
        self.assertEqual(parse_money(""), 0)
        self.assertEqual(parse_datetime("28/12/2026 20:30"),
                         datetime(2026, 12, 28, 20, 30))
        self.assertEqual(parse_datetime("2026-12-28T20:30"),
                         datetime(2026, 12, 28, 20, 30))
        with self.assertRaises(ValueError):
            parse_datetime("không phải ngày")

    def test_product_crud_and_search(self):
        pid = self.store.add_product("Áo thun", "AT01", 99000, 10,
                                     category="Thời trang")
        self.store.add_product("Quần jean", "QJ01", 199000, 3)
        self.assertEqual(len(self.store.list_products()), 2)
        self.assertEqual(len(self.store.list_products("áo")), 1)
        self.store.update_product(pid, "Áo thun mới", "AT01", 109000, 8)
        self.assertEqual(self.store.get_product(pid)["price"], 109000)
        self.store.delete_product(pid)
        self.assertEqual(len(self.store.list_products()), 1)
        with self.assertRaises(ValueError):
            self.store.add_product("  ")

    def test_product_csv_roundtrip(self):
        text = ("ten,sku,gia,ton_kho,link,danh_muc,mo_ta\n"
                "Bánh tráng,BT01,15000,100,,Ăn vặt,Ngon\n"
                ",XX,1,1,,,\n")
        self.assertEqual(self.store.import_products_csv(text), 1)
        exported = self.store.export_products_csv()
        self.assertIn("Bánh tráng", exported)
        other = Store(Path(self.tmp.name) / "other.db")
        self.assertEqual(other.import_products_csv(exported), 1)
        self.assertEqual(other.list_products()[0]["price"], 15000)
        other.close()

    def test_bump_schedule_and_reschedule(self):
        pid = self.store.add_product("Sản phẩm A")
        past = datetime.now() - timedelta(hours=9)
        bid = self.store.add_bump(pid, past, repeat_hours=4)
        self.assertEqual(len(self.store.due_bumps()), 1)
        self.store.mark_bump_done(bid)
        bumps = self.store.list_bumps()
        self.assertEqual(len(bumps), 1)
        self.assertGreater(parse_datetime(bumps[0]["scheduled_at"]),
                           datetime.now())
        self.assertTrue(bumps[0]["last_done_at"])
        # Lịch không lặp: đẩy xong thì biến mất
        bid2 = self.store.add_bump(pid, datetime.now() - timedelta(minutes=1), 0)
        self.store.mark_bump_done(bid2)
        self.assertEqual(len(self.store.list_bumps()), 1)
        # next_bump_time bỏ qua mốc đã qua
        nxt = next_bump_time(datetime(2026, 1, 1, 0, 0), 4,
                             now=datetime(2026, 1, 1, 9, 0))
        self.assertEqual(nxt, datetime(2026, 1, 1, 12, 0))

    def test_orders_dashboard_and_csv(self):
        self.store.add_order("D1", "Khách A", "SP1", 100000, "Chờ xác nhận")
        self.store.add_order("D2", "Khách B", "SP2", 200000, "Đã giao")
        self.store.add_order("D3", "Khách C", "SP3", 50000, "Đã hủy")
        self.store.add_product("SP tồn thấp", stock=2)
        dash = self.store.dashboard()
        self.assertEqual(dash["pending_orders"], 1)
        self.assertEqual(dash["revenue"], 300000)  # đơn hủy không tính
        self.assertEqual(len(dash["low_stock"]), 1)
        exported = self.store.export_orders_csv()
        self.assertIn("ma_don,khach_hang", exported)
        self.store.clear_all()
        self.assertEqual(self.store.import_orders_csv(exported), 3)
        with self.assertRaises(ValueError):
            self.store.add_order("", "")

    def test_templates_and_review_reply(self):
        msg = message_template("new", "chị Lan", "áo thun", "D123", "Shop ABC")
        self.assertIn("chị Lan", msg)
        self.assertIn("D123", msg)
        for kind in ("shipping", "delivered", "review", "promo"):
            self.assertTrue(message_template(kind))
        good = review_reply(5, "anh Nam", shop="Shop ABC")
        self.assertIn("5 sao", good)
        bad = review_reply(1, "anh Nam", "giao chậm", "Shop ABC")
        self.assertIn("xin lỗi", bad)
        self.assertIn("giao chậm", bad)

    def test_backup_restore_and_sample(self):
        self.store.save_shop("Shop ABC", "https://shopee.vn/shopabc")
        self.store.load_sample_data()
        backup = self.store.backup_json()
        self.store.clear_all()
        self.assertEqual(self.store.list_products(), [])
        self.store.restore_json(backup)
        self.assertEqual(self.store.shop()["name"], "Shop ABC")
        self.assertEqual(len(self.store.list_products()), 2)
        self.assertEqual(len(self.store.list_bumps()), 1)
        self.assertEqual(len(self.store.list_orders()), 1)
        with self.assertRaises(ValueError):
            self.store.restore_dict({"khong": "hop le"})


if __name__ == "__main__":
    unittest.main()
