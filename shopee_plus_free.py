#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Shopee Plus Miễn Phí — ứng dụng quản lý gian hàng Shopee cho Windows.

Nguyên tắc an toàn:
- Không lưu mật khẩu, cookie hay token Shopee.
- Không tự đăng nhập, không seeding / like / follow chéo / nhắn tin hàng loạt.
- Không sao chép sản phẩm của shop khác.
- Việc đẩy sản phẩm và gửi tin được người dùng tự xác nhận trên trang
  chính thức của Shopee (Kênh Người Bán).

Chỉ dùng thư viện chuẩn của Python (Tkinter + SQLite) để nhẹ máy.
Dữ liệu lưu tại %APPDATA%\\ShopeePlusFree\\shopee_plus_free.db trên Windows.
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
import sqlite3
import sys
import webbrowser
from datetime import datetime, timedelta
from pathlib import Path

APP_NAME = "Shopee Plus Miễn Phí"
APP_VERSION = "1.0.0"
SELLER_CENTRE_URL = "https://banhang.shopee.vn/"
ORDER_STATUSES = ["Chờ xác nhận", "Đang giao", "Đã giao", "Đã hủy", "Hoàn hàng"]
PRODUCT_CSV_FIELDS = ["ten", "sku", "gia", "ton_kho", "link", "danh_muc", "mo_ta"]
ORDER_CSV_FIELDS = ["ma_don", "khach_hang", "san_pham", "gia_tri", "trang_thai"]
MESSAGE_TYPES = {
    "new": "Đơn mới",
    "shipping": "Đang giao",
    "delivered": "Đã giao",
    "review": "Xin đánh giá",
    "promo": "Khuyến mãi khách cũ",
}


# --------------------------------------------------------------------------
# Đường dẫn dữ liệu
# --------------------------------------------------------------------------
def default_data_dir() -> Path:
    """Thư mục lưu dữ liệu: %APPDATA%\\ShopeePlusFree trên Windows."""
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "ShopeePlusFree"
    if sys.platform.startswith("win"):
        return Path.home() / "AppData" / "Roaming" / "ShopeePlusFree"
    # Linux/macOS (chạy thử): thư mục cạnh file chương trình.
    return Path(__file__).resolve().parent / "data"


def default_db_path() -> Path:
    return default_data_dir() / "shopee_plus_free.db"


# --------------------------------------------------------------------------
# Tiện ích dùng chung (test được không cần giao diện)
# --------------------------------------------------------------------------
def format_money(value) -> str:
    try:
        number = int(round(float(value or 0)))
    except (TypeError, ValueError):
        number = 0
    return f"{number:,}".replace(",", ".") + "₫"


def parse_money(value) -> int:
    """Đọc số tiền từ chuỗi kiểu '99.000', '99000₫', '99,000'."""
    if isinstance(value, (int, float)):
        return int(value)
    digits = re.sub(r"[^\d]", "", str(value or ""))
    return int(digits) if digits else 0


def parse_int(value) -> int:
    try:
        return int(float(str(value).strip() or 0))
    except (TypeError, ValueError):
        return 0


def parse_datetime(value: str) -> datetime:
    """Chấp nhận 'YYYY-MM-DD HH:MM', 'YYYY-MM-DDTHH:MM', 'DD/MM/YYYY HH:MM'."""
    text = str(value or "").strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M",
                "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    raise ValueError(f"Thời gian không hợp lệ: {value!r}. Dùng dạng 2026-12-28 20:30")


def format_datetime(value) -> str:
    if isinstance(value, str):
        try:
            value = parse_datetime(value)
        except ValueError:
            return value
    return value.strftime("%d/%m/%Y %H:%M")


def next_bump_time(current: datetime, repeat_hours: int,
                   now: datetime | None = None) -> datetime:
    """Hẹn lần đẩy tiếp theo sau khi đã đẩy (bỏ qua các mốc đã qua)."""
    now = now or datetime.now()
    nxt = current
    if repeat_hours and repeat_hours > 0:
        while nxt <= now:
            nxt = nxt + timedelta(hours=repeat_hours)
    return nxt


def message_template(kind: str, customer: str = "", product: str = "",
                     order_code: str = "", shop: str = "") -> str:
    c = (customer or "").strip() or "anh/chị"
    p = (product or "").strip() or "sản phẩm"
    code = (order_code or "").strip()
    shop_name = (shop or "").strip() or "shop"
    templates = {
        "new": (f"Dạ {shop_name} cảm ơn {c} đã đặt {p}"
                + (f" (mã đơn {code})" if code else "")
                + ". Shop sẽ kiểm tra và đóng gói cẩn thận, gửi đi trong "
                  "thời gian sớm nhất ạ."),
        "shipping": (f"Dạ {c} ơi, đơn {code or p} đang được vận chuyển. "
                     f"{c} để ý điện thoại giúp shop để nhận hàng thuận tiện "
                     f"nhé. Cảm ơn {c} nhiều ạ!"),
        "delivered": (f"Dạ {shop_name} cảm ơn {c} đã nhận {p}. Nếu sản phẩm "
                      f"có vấn đề gì, {c} nhắn shop để được hỗ trợ ngay nhé. "
                      f"Chúc {c} dùng sản phẩm thật ưng ý ạ!"),
        "review": (f"Dạ {c} ơi, nếu hài lòng với {p}, {c} cho shop xin đánh "
                   f"giá 5 sao để shop có thêm động lực phục vụ tốt hơn nhé. "
                   f"{shop_name} cảm ơn {c} rất nhiều ạ!"),
        "promo": (f"Dạ {shop_name} chào {c}, cảm ơn {c} đã ủng hộ shop trước "
                  f"đây. Hiện shop có chương trình ưu đãi cho khách cũ, {c} "
                  f"ghé xem {p} và các sản phẩm mới của shop nhé!"),
    }
    return templates.get(kind, templates["new"])


def review_reply(stars: int, customer: str = "", comment: str = "",
                 shop: str = "") -> str:
    stars = max(1, min(5, parse_int(stars) or 5))
    c = (customer or "").strip() or "anh/chị"
    note = (comment or "").strip()
    shop_name = (shop or "").strip() or "Shop"
    if stars >= 4:
        return (f"Dạ {shop_name} cảm ơn {c} đã đánh giá {stars} sao và ủng hộ "
                f"shop. Rất vui vì sản phẩm làm {c} hài lòng. Mong sớm được "
                f"phục vụ {c} trong những đơn tiếp theo ạ!")
    return (f"Dạ {shop_name} rất xin lỗi {c} vì trải nghiệm chưa được như mong "
            f"đợi" + (f" về việc {note}" if note else "")
            + f". Shop đã ghi nhận góp ý và sẽ kiểm tra, cải thiện ngay. {c} "
              f"nhắn tin cho shop để được hỗ trợ xử lý cụ thể nhé. Cảm ơn {c} "
              f"đã góp ý ạ!")


def _read_csv_rows(text: str) -> list[dict]:
    text = text.lstrip("\ufeff")
    reader = csv.DictReader(io.StringIO(text))
    rows = []
    for raw in reader:
        row = {(k or "").strip().lower(): (v or "").strip()
               for k, v in raw.items() if k}
        if any(row.values()):
            rows.append(row)
    return rows


def _write_csv(fields: list[str], rows: list[dict]) -> str:
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=fields)
    writer.writeheader()
    for row in rows:
        writer.writerow({f: row.get(f, "") for f in fields})
    return out.getvalue()


# --------------------------------------------------------------------------
# Lớp dữ liệu SQLite
# --------------------------------------------------------------------------
class Store:
    def __init__(self, db_path: str | Path | None = None):
        self.db_path = Path(db_path) if db_path else default_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def close(self):
        self.conn.close()

    def _init_schema(self):
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY, value TEXT NOT NULL DEFAULT '');
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL, sku TEXT NOT NULL DEFAULT '',
                price INTEGER NOT NULL DEFAULT 0,
                stock INTEGER NOT NULL DEFAULT 0,
                link TEXT NOT NULL DEFAULT '', category TEXT NOT NULL DEFAULT '',
                description TEXT NOT NULL DEFAULT '');
            CREATE TABLE IF NOT EXISTS bumps (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
                scheduled_at TEXT NOT NULL,
                repeat_hours INTEGER NOT NULL DEFAULT 0,
                last_done_at TEXT NOT NULL DEFAULT '');
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL DEFAULT '', customer TEXT NOT NULL DEFAULT '',
                product TEXT NOT NULL DEFAULT '',
                amount INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'Chờ xác nhận',
                created_at TEXT NOT NULL DEFAULT '');
            """
        )
        self.conn.commit()

    # ----- cài đặt / shop -----
    def get_setting(self, key: str, default: str = "") -> str:
        row = self.conn.execute(
            "SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key: str, value: str):
        self.conn.execute(
            "INSERT INTO settings(key,value) VALUES(?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value or ""))
        self.conn.commit()

    def shop(self) -> dict:
        return {"name": self.get_setting("shop_name"),
                "link": self.get_setting("shop_link")}

    def save_shop(self, name: str, link: str):
        self.set_setting("shop_name", (name or "").strip())
        self.set_setting("shop_link", (link or "").strip())

    # ----- sản phẩm -----
    def add_product(self, name, sku="", price=0, stock=0, link="",
                    category="", description="") -> int:
        name = (name or "").strip()
        if not name:
            raise ValueError("Vui lòng nhập tên sản phẩm.")
        cur = self.conn.execute(
            "INSERT INTO products(name,sku,price,stock,link,category,description)"
            " VALUES(?,?,?,?,?,?,?)",
            (name, (sku or "").strip(), parse_money(price), parse_int(stock),
             (link or "").strip(), (category or "").strip(),
             (description or "").strip()))
        self.conn.commit()
        return int(cur.lastrowid)

    def update_product(self, product_id, name, sku="", price=0, stock=0,
                       link="", category="", description=""):
        name = (name or "").strip()
        if not name:
            raise ValueError("Vui lòng nhập tên sản phẩm.")
        self.conn.execute(
            "UPDATE products SET name=?,sku=?,price=?,stock=?,link=?,"
            "category=?,description=? WHERE id=?",
            (name, (sku or "").strip(), parse_money(price), parse_int(stock),
             (link or "").strip(), (category or "").strip(),
             (description or "").strip(), int(product_id)))
        self.conn.commit()

    def delete_product(self, product_id):
        self.conn.execute("DELETE FROM bumps WHERE product_id=?",
                          (int(product_id),))
        self.conn.execute("DELETE FROM products WHERE id=?",
                          (int(product_id),))
        self.conn.commit()

    def list_products(self, query: str = "") -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM products ORDER BY name COLLATE NOCASE").fetchall()
        items = [dict(r) for r in rows]
        q = (query or "").strip().lower()
        if q:
            items = [p for p in items
                     if q in f"{p['name']} {p['sku']} {p['category']}".lower()]
        return items

    def get_product(self, product_id) -> dict | None:
        row = self.conn.execute("SELECT * FROM products WHERE id=?",
                                (int(product_id),)).fetchone()
        return dict(row) if row else None

    def import_products_csv(self, text: str) -> int:
        count = 0
        for row in _read_csv_rows(text):
            if row.get("ten"):
                self.add_product(row["ten"], row.get("sku", ""),
                                 row.get("gia", 0), row.get("ton_kho", 0),
                                 row.get("link", ""), row.get("danh_muc", ""),
                                 row.get("mo_ta", ""))
                count += 1
        return count

    def export_products_csv(self) -> str:
        rows = [{"ten": p["name"], "sku": p["sku"], "gia": p["price"],
                 "ton_kho": p["stock"], "link": p["link"],
                 "danh_muc": p["category"], "mo_ta": p["description"]}
                for p in self.list_products()]
        return _write_csv(PRODUCT_CSV_FIELDS, rows)

    # ----- lịch đẩy sản phẩm -----
    def add_bump(self, product_id, scheduled_at, repeat_hours=0) -> int:
        when = (scheduled_at if isinstance(scheduled_at, datetime)
                else parse_datetime(scheduled_at))
        cur = self.conn.execute(
            "INSERT INTO bumps(product_id,scheduled_at,repeat_hours) VALUES(?,?,?)",
            (int(product_id), when.strftime("%Y-%m-%d %H:%M"),
             max(0, parse_int(repeat_hours))))
        self.conn.commit()
        return int(cur.lastrowid)

    def list_bumps(self) -> list[dict]:
        rows = self.conn.execute(
            "SELECT b.*, p.name AS product_name FROM bumps b "
            "JOIN products p ON p.id=b.product_id ORDER BY b.scheduled_at"
        ).fetchall()
        return [dict(r) for r in rows]

    def due_bumps(self, now: datetime | None = None) -> list[dict]:
        now = now or datetime.now()
        return [b for b in self.list_bumps()
                if parse_datetime(b["scheduled_at"]) <= now]

    def mark_bump_done(self, bump_id, now: datetime | None = None):
        now = now or datetime.now()
        row = self.conn.execute("SELECT * FROM bumps WHERE id=?",
                                (int(bump_id),)).fetchone()
        if not row:
            return
        if row["repeat_hours"] and row["repeat_hours"] > 0:
            nxt = next_bump_time(parse_datetime(row["scheduled_at"]),
                                 row["repeat_hours"], now)
            self.conn.execute(
                "UPDATE bumps SET scheduled_at=?, last_done_at=? WHERE id=?",
                (nxt.strftime("%Y-%m-%d %H:%M"),
                 now.strftime("%Y-%m-%d %H:%M"), int(bump_id)))
        else:
            self.conn.execute("DELETE FROM bumps WHERE id=?", (int(bump_id),))
        self.conn.commit()

    def delete_bump(self, bump_id):
        self.conn.execute("DELETE FROM bumps WHERE id=?", (int(bump_id),))
        self.conn.commit()

    # ----- đơn hàng / khách hàng -----
    def add_order(self, code="", customer="", product="", amount=0,
                  status="Chờ xác nhận") -> int:
        if not (code or "").strip() and not (customer or "").strip():
            raise ValueError("Nhập mã đơn hoặc tên khách.")
        if status not in ORDER_STATUSES:
            status = "Chờ xác nhận"
        cur = self.conn.execute(
            "INSERT INTO orders(code,customer,product,amount,status,created_at)"
            " VALUES(?,?,?,?,?,?)",
            ((code or "").strip(), (customer or "").strip(),
             (product or "").strip(), parse_money(amount), status,
             datetime.now().strftime("%Y-%m-%d %H:%M")))
        self.conn.commit()
        return int(cur.lastrowid)

    def update_order_status(self, order_id, status):
        if status not in ORDER_STATUSES:
            raise ValueError("Trạng thái đơn không hợp lệ.")
        self.conn.execute("UPDATE orders SET status=? WHERE id=?",
                          (status, int(order_id)))
        self.conn.commit()

    def delete_order(self, order_id):
        self.conn.execute("DELETE FROM orders WHERE id=?", (int(order_id),))
        self.conn.commit()

    def list_orders(self) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM orders ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]

    def import_orders_csv(self, text: str) -> int:
        count = 0
        for row in _read_csv_rows(text):
            if row.get("ma_don") or row.get("khach_hang"):
                self.add_order(row.get("ma_don", ""), row.get("khach_hang", ""),
                               row.get("san_pham", ""), row.get("gia_tri", 0),
                               row.get("trang_thai", "Chờ xác nhận"))
                count += 1
        return count

    def export_orders_csv(self) -> str:
        rows = [{"ma_don": o["code"], "khach_hang": o["customer"],
                 "san_pham": o["product"], "gia_tri": o["amount"],
                 "trang_thai": o["status"]}
                for o in reversed(self.list_orders())]
        return _write_csv(ORDER_CSV_FIELDS, rows)

    # ----- tổng quan -----
    def dashboard(self, now: datetime | None = None) -> dict:
        products = self.list_products()
        orders = self.list_orders()
        return {
            "product_count": len(products),
            "due_bumps": self.due_bumps(now),
            "pending_orders": sum(1 for o in orders
                                  if o["status"] == "Chờ xác nhận"),
            "order_count": len(orders),
            "revenue": sum(o["amount"] for o in orders
                           if o["status"] not in ("Đã hủy", "Hoàn hàng")),
            "low_stock": [p for p in products if p["stock"] <= 5],
        }

    # ----- sao lưu / khôi phục / dữ liệu mẫu -----
    def backup_dict(self) -> dict:
        return {
            "app": "ShopeePlusFree", "version": APP_VERSION,
            "exported_at": datetime.now().isoformat(timespec="seconds"),
            "shop": self.shop(),
            "products": self.list_products(),
            "bumps": self.list_bumps(),
            "orders": list(reversed(self.list_orders())),
        }

    def backup_json(self) -> str:
        return json.dumps(self.backup_dict(), ensure_ascii=False, indent=2)

    def restore_dict(self, data: dict):
        if not isinstance(data, dict) or not isinstance(data.get("products"), list):
            raise ValueError("File sao lưu không hợp lệ.")
        self.clear_all()
        shop = data.get("shop") or {}
        self.save_shop(shop.get("name", ""), shop.get("link", ""))
        id_map = {}
        for p in data.get("products", []):
            new_id = self.add_product(
                p.get("name", ""), p.get("sku", ""), p.get("price", 0),
                p.get("stock", 0), p.get("link", ""), p.get("category", ""),
                p.get("description", ""))
            if p.get("id") is not None:
                id_map[p["id"]] = new_id
        for b in data.get("bumps", []):
            pid = id_map.get(b.get("product_id"))
            if pid and b.get("scheduled_at"):
                self.add_bump(pid, b["scheduled_at"], b.get("repeat_hours", 0))
        for o in data.get("orders", []):
            self.add_order(o.get("code", ""), o.get("customer", ""),
                           o.get("product", ""), o.get("amount", 0),
                           o.get("status", "Chờ xác nhận"))

    def restore_json(self, text: str):
        self.restore_dict(json.loads(text))

    def load_sample_data(self):
        p1 = self.add_product("Sản phẩm mẫu 1", "SP001", 99000, 50, "",
                              "Mẫu", "Sửa hoặc xóa sản phẩm mẫu này")
        self.add_product("Sản phẩm mẫu 2", "SP002", 149000, 3, "",
                         "Mẫu", "Tồn kho thấp để kiểm tra cảnh báo")
        self.add_bump(p1, datetime.now() + timedelta(minutes=5), 4)
        self.add_order("DON-MAU-001", "Khách mẫu", "Sản phẩm mẫu 1",
                       99000, "Đang giao")

    def clear_all(self):
        self.conn.executescript(
            "DELETE FROM bumps; DELETE FROM orders; DELETE FROM products;"
            "DELETE FROM settings;")
        self.conn.commit()


# --------------------------------------------------------------------------
# Giao diện Tkinter
# --------------------------------------------------------------------------
def run_gui(db_path: str | Path | None = None):
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    ORANGE = "#ee4d2d"
    store = Store(db_path)

    root = tk.Tk()
    root.title(f"{APP_NAME} {APP_VERSION}")
    root.geometry("1080x720")
    root.minsize(860, 560)
    try:  # icon khi chạy từ mã nguồn / bản đóng gói
        icon = Path(__file__).resolve().parent / "app.ico"
        if icon.exists():
            root.iconbitmap(str(icon))
    except Exception:
        pass

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure("TButton", padding=6)
    style.configure("Accent.TButton", background=ORANGE, foreground="white",
                    padding=7)
    style.map("Accent.TButton", background=[("active", "#d63f21")])
    style.configure("Header.TLabel", font=("Segoe UI", 16, "bold"),
                    foreground=ORANGE)
    style.configure("Stat.TLabel", font=("Segoe UI", 20, "bold"),
                    foreground=ORANGE)
    style.configure("Treeview", rowheight=26)

    header = ttk.Frame(root, padding=(14, 10))
    header.pack(fill="x")
    ttk.Label(header, text="🛍  " + APP_NAME, style="Header.TLabel").pack(side="left")
    ttk.Label(header, text="Miễn phí • Không cần key • Không lưu mật khẩu Shopee",
              foreground="#555555").pack(side="left", padx=14)
    ttk.Button(header, text="Mở Kênh Người Bán Shopee", style="Accent.TButton",
               command=lambda: webbrowser.open(SELLER_CENTRE_URL)).pack(side="right")

    ttk.Label(root, padding=(14, 0),
              text="An toàn tài khoản: app không lưu mật khẩu/cookie/token. "
                   "Đẩy sản phẩm và gửi tin được bạn tự xác nhận trên trang "
                   "chính thức của Shopee.",
              foreground="#8a5a00", wraplength=1040).pack(fill="x")

    notebook = ttk.Notebook(root)
    notebook.pack(fill="both", expand=True, padx=12, pady=10)

    def make_tab(title):
        frame = ttk.Frame(notebook, padding=12)
        notebook.add(frame, text=title)
        return frame

    def entry(parent, row, col, label, width=24, colspan=1):
        ttk.Label(parent, text=label).grid(row=row, column=col, sticky="w",
                                           padx=4, pady=3)
        var = tk.StringVar()
        ttk.Entry(parent, textvariable=var, width=width).grid(
            row=row + 1, column=col, columnspan=colspan, sticky="ew",
            padx=4, pady=3)
        return var

    def tree(parent, columns, headings, widths):
        view = ttk.Treeview(parent, columns=columns, show="headings",
                            selectmode="browse")
        for col, head, width in zip(columns, headings, widths):
            view.heading(col, text=head)
            view.column(col, width=width, anchor="w")
        view.tag_configure("due", background="#ffe3dc")
        view.tag_configure("low", background="#fff3cd")
        scroll = ttk.Scrollbar(parent, orient="vertical", command=view.yview)
        view.configure(yscrollcommand=scroll.set)
        view.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        return view

    def selected_id(view):
        sel = view.selection()
        return int(sel[0]) if sel else None

    def copy_text(widget):
        text = widget.get("1.0", "end").strip()
        root.clipboard_clear()
        root.clipboard_append(text)
        root.update()
        messagebox.showinfo(APP_NAME, "Đã sao chép. Dán vào Shopee để gửi.")

    def save_text_file(title, default_name, content):
        path = filedialog.asksaveasfilename(
            title=title, initialfile=default_name,
            defaultextension=Path(default_name).suffix,
            filetypes=[("File dữ liệu", "*" + Path(default_name).suffix),
                       ("Tất cả", "*.*")])
        if path:
            Path(path).write_text(content, encoding="utf-8-sig")
            messagebox.showinfo(APP_NAME, f"Đã lưu: {path}")

    def open_text_file(title, extensions):
        path = filedialog.askopenfilename(
            title=title,
            filetypes=[("File dữ liệu", extensions), ("Tất cả", "*.*")])
        if not path:
            return None
        return Path(path).read_text(encoding="utf-8-sig")

    # ================= Tổng quan =================
    tab_home = make_tab("Tổng quan")
    stats = {}
    stat_frame = ttk.Frame(tab_home)
    stat_frame.pack(fill="x")
    for i, (key, label) in enumerate([
            ("products", "Sản phẩm"), ("due", "Lịch đẩy tới hạn"),
            ("pending", "Đơn chờ xác nhận"), ("revenue", "Doanh thu đã ghi")]):
        box = ttk.LabelFrame(stat_frame, text=label, padding=10)
        box.grid(row=0, column=i, sticky="nsew", padx=5)
        stat_frame.columnconfigure(i, weight=1)
        stats[key] = ttk.Label(box, text="0", style="Stat.TLabel")
        stats[key].pack()

    shop_frame = ttk.LabelFrame(tab_home, text="Thông tin gian hàng", padding=10)
    shop_frame.pack(fill="x", pady=12)
    for col in range(4):
        shop_frame.columnconfigure(col, weight=1)
    shop_name_var = entry(shop_frame, 0, 0, "Tên shop", colspan=2)
    shop_link_var = entry(shop_frame, 0, 2, "Link shop", colspan=2)

    def save_shop():
        store.save_shop(shop_name_var.get(), shop_link_var.get())
        refresh_all()
        messagebox.showinfo(APP_NAME, "Đã lưu thông tin shop.")

    def open_shop_link():
        link = shop_link_var.get().strip()
        webbrowser.open(link if link else SELLER_CENTRE_URL)

    ttk.Button(shop_frame, text="Lưu shop", style="Accent.TButton",
               command=save_shop).grid(row=2, column=0, padx=4, pady=6, sticky="w")
    ttk.Button(shop_frame, text="Mở link shop / Kênh Người Bán",
               command=open_shop_link).grid(row=2, column=1, padx=4, pady=6,
                                            sticky="w")
    todo = tk.Text(tab_home, height=10, wrap="word", font=("Segoe UI", 11))
    todo.pack(fill="both", expand=True)

    # ================= Sản phẩm =================
    tab_products = make_tab("Sản phẩm")
    form = ttk.LabelFrame(tab_products, text="Thêm / sửa sản phẩm", padding=8)
    form.pack(fill="x")
    for col in range(4):
        form.columnconfigure(col, weight=1)
    p_name = entry(form, 0, 0, "Tên sản phẩm *", colspan=2)
    p_sku = entry(form, 0, 2, "Mã SKU")
    p_cat = entry(form, 0, 3, "Danh mục")
    p_price = entry(form, 2, 0, "Giá bán (VNĐ)")
    p_stock = entry(form, 2, 1, "Tồn kho")
    p_link = entry(form, 2, 2, "Link sản phẩm", colspan=2)
    ttk.Label(form, text="Mô tả / ghi chú").grid(row=4, column=0, sticky="w",
                                                 padx=4)
    p_desc = tk.Text(form, height=3, wrap="word")
    p_desc.grid(row=5, column=0, columnspan=4, sticky="ew", padx=4, pady=3)
    editing_product = {"id": None}

    def clear_product_form():
        editing_product["id"] = None
        for var in (p_name, p_sku, p_cat, p_price, p_stock, p_link):
            var.set("")
        p_desc.delete("1.0", "end")

    def save_product():
        try:
            values = dict(name=p_name.get(), sku=p_sku.get(),
                          price=p_price.get(), stock=p_stock.get(),
                          link=p_link.get(), category=p_cat.get(),
                          description=p_desc.get("1.0", "end").strip())
            if editing_product["id"]:
                store.update_product(editing_product["id"], **values)
            else:
                store.add_product(**values)
        except ValueError as exc:
            messagebox.showwarning(APP_NAME, str(exc))
            return
        clear_product_form()
        refresh_all()

    btns = ttk.Frame(form)
    btns.grid(row=6, column=0, columnspan=4, sticky="w", pady=6)
    ttk.Button(btns, text="Lưu sản phẩm", style="Accent.TButton",
               command=save_product).pack(side="left", padx=4)
    ttk.Button(btns, text="Làm mới form",
               command=clear_product_form).pack(side="left", padx=4)

    search_frame = ttk.Frame(tab_products)
    search_frame.pack(fill="x", pady=8)
    ttk.Label(search_frame, text="Tìm sản phẩm:").pack(side="left")
    p_search = tk.StringVar()
    search_entry = ttk.Entry(search_frame, textvariable=p_search, width=36)
    search_entry.pack(side="left", padx=6)
    search_entry.bind("<KeyRelease>", lambda _e: refresh_products())

    def import_products():
        text = open_text_file("Nhập sản phẩm từ CSV", "*.csv")
        if text is None:
            return
        count = store.import_products_csv(text)
        refresh_all()
        messagebox.showinfo(APP_NAME, f"Đã nhập {count} sản phẩm.")

    ttk.Button(search_frame, text="Nhập CSV",
               command=import_products).pack(side="left", padx=4)
    ttk.Button(search_frame, text="Xuất CSV",
               command=lambda: save_text_file(
                   "Xuất sản phẩm", "san-pham-shopee.csv",
                   store.export_products_csv())).pack(side="left", padx=4)
    ttk.Label(search_frame,
              text="CSV: ten,sku,gia,ton_kho,link,danh_muc,mo_ta").pack(
                  side="left", padx=8)

    product_box = ttk.Frame(tab_products)
    product_box.pack(fill="both", expand=True)
    product_tree = tree(product_box,
                        ("name", "sku", "price", "stock", "category"),
                        ("Sản phẩm", "SKU", "Giá", "Tồn", "Danh mục"),
                        (420, 110, 110, 70, 160))

    def edit_product():
        pid = selected_id(product_tree)
        product = store.get_product(pid) if pid else None
        if not product:
            messagebox.showinfo(APP_NAME, "Chọn một sản phẩm trong danh sách.")
            return
        editing_product["id"] = pid
        p_name.set(product["name"]); p_sku.set(product["sku"])
        p_cat.set(product["category"]); p_price.set(str(product["price"]))
        p_stock.set(str(product["stock"])); p_link.set(product["link"])
        p_desc.delete("1.0", "end"); p_desc.insert("1.0", product["description"])

    def delete_product():
        pid = selected_id(product_tree)
        if pid and messagebox.askyesno(APP_NAME, "Xóa sản phẩm này?"):
            store.delete_product(pid)
            clear_product_form()
            refresh_all()

    p_actions = ttk.Frame(tab_products)
    p_actions.pack(fill="x", pady=6)
    ttk.Button(p_actions, text="Sửa sản phẩm đã chọn",
               command=edit_product).pack(side="left", padx=4)
    ttk.Button(p_actions, text="Xóa sản phẩm đã chọn",
               command=delete_product).pack(side="left", padx=4)
    product_tree.bind("<Double-1>", lambda _e: edit_product())

    # ================= Lịch đẩy =================
    tab_bump = make_tab("Lịch đẩy sản phẩm")
    bump_form = ttk.LabelFrame(tab_bump, text="Tạo lịch đẩy", padding=8)
    bump_form.pack(fill="x")
    for col in range(3):
        bump_form.columnconfigure(col, weight=1)
    ttk.Label(bump_form, text="Sản phẩm").grid(row=0, column=0, sticky="w", padx=4)
    bump_product = ttk.Combobox(bump_form, state="readonly")
    bump_product.grid(row=1, column=0, sticky="ew", padx=4, pady=3)
    bump_time = entry(bump_form, 0, 1, "Thời gian đẩy (2026-12-28 20:30)")
    bump_time.set(datetime.now().strftime("%Y-%m-%d %H:%M"))
    bump_repeat = entry(bump_form, 0, 2, "Lặp lại sau (giờ, 0 = không lặp)")
    bump_repeat.set("4")
    bump_product_ids: list[int] = []

    def add_bump():
        idx = bump_product.current()
        if idx < 0 or idx >= len(bump_product_ids):
            messagebox.showwarning(APP_NAME, "Hãy thêm và chọn sản phẩm trước.")
            return
        try:
            store.add_bump(bump_product_ids[idx], bump_time.get(),
                           bump_repeat.get())
        except ValueError as exc:
            messagebox.showwarning(APP_NAME, str(exc))
            return
        refresh_all()

    ttk.Button(bump_form, text="Thêm lịch đẩy", style="Accent.TButton",
               command=add_bump).grid(row=2, column=0, padx=4, pady=6, sticky="w")
    ttk.Label(tab_bump, padding=(0, 6),
              text="Đến giờ: bấm “Mở Shopee” để đẩy trên Kênh Người Bán, "
                   "rồi bấm “Đã đẩy” để app hẹn lần tiếp theo.").pack(anchor="w")
    bump_box = ttk.Frame(tab_bump)
    bump_box.pack(fill="both", expand=True)
    bump_tree = tree(bump_box, ("product", "time", "repeat", "status", "last"),
                     ("Sản phẩm", "Thời gian", "Lặp", "Trạng thái", "Đẩy lần cuối"),
                     (360, 150, 90, 130, 150))

    def mark_done():
        bid = selected_id(bump_tree)
        if not bid:
            messagebox.showinfo(APP_NAME, "Chọn một lịch đẩy trong danh sách.")
            return
        store.mark_bump_done(bid)
        refresh_all()

    def delete_bump():
        bid = selected_id(bump_tree)
        if bid and messagebox.askyesno(APP_NAME, "Xóa lịch đẩy này?"):
            store.delete_bump(bid)
            refresh_all()

    b_actions = ttk.Frame(tab_bump)
    b_actions.pack(fill="x", pady=6)
    ttk.Button(b_actions, text="Mở Shopee (Kênh Người Bán)",
               style="Accent.TButton",
               command=lambda: webbrowser.open(SELLER_CENTRE_URL)).pack(
                   side="left", padx=4)
    ttk.Button(b_actions, text="Đã đẩy", command=mark_done).pack(side="left", padx=4)
    ttk.Button(b_actions, text="Xóa lịch", command=delete_bump).pack(side="left", padx=4)

    # ================= Đơn hàng =================
    tab_orders = make_tab("Đơn & khách hàng")
    order_form = ttk.LabelFrame(tab_orders, text="Ghi đơn hàng", padding=8)
    order_form.pack(fill="x")
    for col in range(5):
        order_form.columnconfigure(col, weight=1)
    o_code = entry(order_form, 0, 0, "Mã đơn")
    o_customer = entry(order_form, 0, 1, "Tên khách")
    o_product = entry(order_form, 0, 2, "Sản phẩm")
    o_amount = entry(order_form, 0, 3, "Giá trị (VNĐ)")
    ttk.Label(order_form, text="Trạng thái").grid(row=0, column=4, sticky="w", padx=4)
    o_status = ttk.Combobox(order_form, values=ORDER_STATUSES, state="readonly")
    o_status.current(0)
    o_status.grid(row=1, column=4, sticky="ew", padx=4, pady=3)

    def add_order():
        try:
            store.add_order(o_code.get(), o_customer.get(), o_product.get(),
                            o_amount.get(), o_status.get())
        except ValueError as exc:
            messagebox.showwarning(APP_NAME, str(exc))
            return
        for var in (o_code, o_customer, o_product, o_amount):
            var.set("")
        refresh_all()

    def import_orders():
        text = open_text_file("Nhập đơn hàng từ CSV", "*.csv")
        if text is None:
            return
        count = store.import_orders_csv(text)
        refresh_all()
        messagebox.showinfo(APP_NAME, f"Đã nhập {count} đơn hàng.")

    obtns = ttk.Frame(order_form)
    obtns.grid(row=2, column=0, columnspan=5, sticky="w", pady=6)
    ttk.Button(obtns, text="Thêm đơn", style="Accent.TButton",
               command=add_order).pack(side="left", padx=4)
    ttk.Button(obtns, text="Nhập CSV", command=import_orders).pack(side="left", padx=4)
    ttk.Button(obtns, text="Xuất CSV",
               command=lambda: save_text_file(
                   "Xuất đơn hàng", "don-hang-shopee.csv",
                   store.export_orders_csv())).pack(side="left", padx=4)
    ttk.Label(obtns, text="CSV: ma_don,khach_hang,san_pham,gia_tri,trang_thai").pack(
        side="left", padx=8)

    order_box = ttk.Frame(tab_orders)
    order_box.pack(fill="both", expand=True, pady=8)
    order_tree = tree(order_box,
                      ("code", "customer", "product", "amount", "status"),
                      ("Mã đơn", "Khách", "Sản phẩm", "Giá trị", "Trạng thái"),
                      (150, 180, 320, 110, 140))

    def cycle_order_status():
        oid = selected_id(order_tree)
        if not oid:
            messagebox.showinfo(APP_NAME, "Chọn một đơn trong danh sách.")
            return
        order = next((o for o in store.list_orders() if o["id"] == oid), None)
        if order:
            idx = ORDER_STATUSES.index(order["status"])
            store.update_order_status(
                oid, ORDER_STATUSES[(idx + 1) % len(ORDER_STATUSES)])
            refresh_all()

    def delete_order():
        oid = selected_id(order_tree)
        if oid and messagebox.askyesno(APP_NAME, "Xóa đơn này?"):
            store.delete_order(oid)
            refresh_all()

    o_actions = ttk.Frame(tab_orders)
    o_actions.pack(fill="x", pady=6)
    ttk.Button(o_actions, text="Chuyển trạng thái tiếp theo",
               command=cycle_order_status).pack(side="left", padx=4)
    ttk.Button(o_actions, text="Xóa đơn đã chọn",
               command=delete_order).pack(side="left", padx=4)

    # ================= Mẫu tin nhắn =================
    tab_msg = make_tab("Mẫu tin nhắn")
    msg_form = ttk.Frame(tab_msg)
    msg_form.pack(fill="x")
    for col in range(4):
        msg_form.columnconfigure(col, weight=1)
    m_customer = entry(msg_form, 0, 0, "Tên khách")
    m_product = entry(msg_form, 0, 1, "Sản phẩm")
    m_code = entry(msg_form, 0, 2, "Mã đơn")
    ttk.Label(msg_form, text="Loại tin").grid(row=0, column=3, sticky="w", padx=4)
    m_type = ttk.Combobox(msg_form, values=list(MESSAGE_TYPES.values()),
                          state="readonly")
    m_type.current(0)
    m_type.grid(row=1, column=3, sticky="ew", padx=4, pady=3)
    m_text = tk.Text(tab_msg, height=9, wrap="word", font=("Segoe UI", 11))
    m_text.pack(fill="both", expand=True, pady=10)

    def render_message(*_args):
        kind = list(MESSAGE_TYPES)[max(0, m_type.current())]
        m_text.delete("1.0", "end")
        m_text.insert("1.0", message_template(
            kind, m_customer.get(), m_product.get(), m_code.get(),
            store.shop()["name"]))

    for var in (m_customer, m_product, m_code):
        var.trace_add("write", render_message)
    m_type.bind("<<ComboboxSelected>>", render_message)
    msg_actions = ttk.Frame(tab_msg)
    msg_actions.pack(fill="x")
    ttk.Button(msg_actions, text="Sao chép tin nhắn", style="Accent.TButton",
               command=lambda: copy_text(m_text)).pack(side="left", padx=4)
    ttk.Button(msg_actions, text="Mở Kênh Người Bán để gửi",
               command=lambda: webbrowser.open(SELLER_CENTRE_URL)).pack(
                   side="left", padx=4)

    # ================= Trả lời đánh giá =================
    tab_review = make_tab("Trả lời đánh giá")
    rev_form = ttk.Frame(tab_review)
    rev_form.pack(fill="x")
    for col in range(3):
        rev_form.columnconfigure(col, weight=1)
    ttk.Label(rev_form, text="Số sao khách đánh giá").grid(
        row=0, column=0, sticky="w", padx=4)
    r_stars = ttk.Combobox(rev_form, values=["5", "4", "3", "2", "1"],
                           state="readonly")
    r_stars.current(0)
    r_stars.grid(row=1, column=0, sticky="ew", padx=4, pady=3)
    r_customer = entry(rev_form, 0, 1, "Tên khách")
    r_comment = entry(rev_form, 0, 2, "Nội dung khách góp ý")
    r_text = tk.Text(tab_review, height=9, wrap="word", font=("Segoe UI", 11))
    r_text.pack(fill="both", expand=True, pady=10)

    def make_reply():
        r_text.delete("1.0", "end")
        r_text.insert("1.0", review_reply(
            parse_int(r_stars.get()), r_customer.get(), r_comment.get(),
            store.shop()["name"]))

    rev_actions = ttk.Frame(tab_review)
    rev_actions.pack(fill="x")
    ttk.Button(rev_actions, text="Tạo câu trả lời", style="Accent.TButton",
               command=make_reply).pack(side="left", padx=4)
    ttk.Button(rev_actions, text="Sao chép câu trả lời",
               command=lambda: copy_text(r_text)).pack(side="left", padx=4)

    # ================= Sao lưu =================
    tab_data = make_tab("Sao lưu dữ liệu")
    ttk.Label(tab_data, wraplength=960, justify="left",
              text="Dữ liệu lưu trên máy này tại:\n" + str(store.db_path)
                   + "\n\nHãy xuất file sao lưu định kỳ để tránh mất dữ liệu "
                     "khi đổi máy hoặc cài lại Windows.").pack(anchor="w")

    def restore_backup():
        text = open_text_file("Khôi phục từ file sao lưu", "*.json")
        if text is None:
            return
        if not messagebox.askyesno(
                APP_NAME, "Khôi phục sẽ thay toàn bộ dữ liệu hiện tại. Tiếp tục?"):
            return
        try:
            store.restore_json(text)
        except Exception as exc:  # file hỏng / sai định dạng
            messagebox.showerror(APP_NAME, f"Không khôi phục được: {exc}")
            return
        refresh_all()
        messagebox.showinfo(APP_NAME, "Đã khôi phục dữ liệu.")

    def load_sample():
        if store.list_products() and not messagebox.askyesno(
                APP_NAME, "Nạp thêm dữ liệu mẫu vào dữ liệu hiện tại?"):
            return
        store.load_sample_data()
        refresh_all()
        messagebox.showinfo(APP_NAME, "Đã nạp dữ liệu mẫu.")

    def clear_all():
        if messagebox.askyesno(
                APP_NAME, "Xóa TOÀN BỘ dữ liệu trong app? Hãy sao lưu trước nếu cần."):
            store.clear_all()
            clear_product_form()
            refresh_all()

    data_actions = ttk.Frame(tab_data)
    data_actions.pack(fill="x", pady=14)
    ttk.Button(data_actions, text="Tải file sao lưu", style="Accent.TButton",
               command=lambda: save_text_file(
                   "Sao lưu dữ liệu", "shopee-plus-free-sao-luu.json",
                   store.backup_json())).pack(side="left", padx=4)
    ttk.Button(data_actions, text="Khôi phục từ file",
               command=restore_backup).pack(side="left", padx=4)
    ttk.Button(data_actions, text="Nạp dữ liệu mẫu",
               command=load_sample).pack(side="left", padx=4)
    ttk.Button(data_actions, text="Xóa toàn bộ dữ liệu",
               command=clear_all).pack(side="left", padx=4)

    ttk.Label(tab_data, justify="left", text=(
        "Hướng dẫn nhanh:\n"
        "1. Nhập tên shop ở tab Tổng quan.\n"
        "2. Thêm sản phẩm bằng tay hoặc nhập CSV ở tab Sản phẩm.\n"
        "3. Tạo lịch ở tab Lịch đẩy sản phẩm; đến giờ app báo nhắc khi đang mở.\n"
        "4. Ghi đơn hàng để theo dõi doanh thu, chăm sóc khách bằng mẫu tin nhắn.\n"
        "5. Xuất file sao lưu sau mỗi lần cập nhật nhiều dữ liệu.")).pack(anchor="w")

    # ================= Làm mới dữ liệu =================
    def refresh_products():
        product_tree.delete(*product_tree.get_children())
        for p in store.list_products(p_search.get()):
            product_tree.insert(
                "", "end", iid=str(p["id"]),
                values=(p["name"], p["sku"], format_money(p["price"]),
                        p["stock"], p["category"]),
                tags=("low",) if p["stock"] <= 5 else ())

    def refresh_all():
        shop = store.shop()
        if shop_name_var.get() != shop["name"]:
            shop_name_var.set(shop["name"])
        if shop_link_var.get() != shop["link"]:
            shop_link_var.set(shop["link"])
        dash = store.dashboard()
        stats["products"].configure(text=str(dash["product_count"]))
        stats["due"].configure(text=str(len(dash["due_bumps"])))
        stats["pending"].configure(text=str(dash["pending_orders"]))
        stats["revenue"].configure(text=format_money(dash["revenue"]))
        lines = []
        if dash["due_bumps"]:
            lines.append(f"⏰ {len(dash['due_bumps'])} sản phẩm tới hạn đẩy — "
                         "vào tab “Lịch đẩy sản phẩm” để xử lý.")
        if dash["low_stock"]:
            lines.append("⚠️ Tồn kho thấp: " + ", ".join(
                f"{p['name']} ({p['stock']})" for p in dash["low_stock"]))
        if dash["pending_orders"]:
            lines.append(f"📦 {dash['pending_orders']} đơn chờ xác nhận.")
        if not lines:
            lines.append("Chưa có việc gấp. Thêm sản phẩm và tạo lịch đẩy để bắt đầu.")
        todo.delete("1.0", "end")
        todo.insert("1.0", "Việc cần làm hôm nay\n\n" + "\n".join(lines))

        refresh_products()
        products = store.list_products()
        bump_product_ids.clear()
        bump_product_ids.extend(p["id"] for p in products)
        bump_product.configure(values=[p["name"] for p in products])
        if products and bump_product.current() < 0:
            bump_product.current(0)

        now = datetime.now()
        bump_tree.delete(*bump_tree.get_children())
        for b in store.list_bumps():
            due = parse_datetime(b["scheduled_at"]) <= now
            bump_tree.insert(
                "", "end", iid=str(b["id"]),
                values=(b["product_name"], format_datetime(b["scheduled_at"]),
                        f"{b['repeat_hours']} giờ" if b["repeat_hours"] else "Không",
                        "Tới hạn đẩy" if due else "Đang chờ",
                        format_datetime(b["last_done_at"]) if b["last_done_at"] else "—"),
                tags=("due",) if due else ())

        order_tree.delete(*order_tree.get_children())
        for o in store.list_orders():
            order_tree.insert(
                "", "end", iid=str(o["id"]),
                values=(o["code"], o["customer"], o["product"],
                        format_money(o["amount"]), o["status"]))
        render_message()

    # Nhắc lịch đẩy khi app đang mở (kiểm tra mỗi phút).
    notified: set[int] = set()

    def check_due():
        due = store.due_bumps()
        fresh = [b for b in due if b["id"] not in notified]
        if fresh:
            notified.update(b["id"] for b in fresh)
            root.bell()
            names = "\n".join("• " + b["product_name"] for b in fresh)
            messagebox.showinfo(
                APP_NAME,
                "Tới giờ đẩy sản phẩm:\n" + names
                + "\n\nMở Kênh Người Bán Shopee để đẩy, rồi bấm “Đã đẩy” "
                  "trong app.")
            refresh_all()
        root.after(60_000, check_due)

    refresh_all()
    root.after(5_000, check_due)
    root.protocol("WM_DELETE_WINDOW", lambda: (store.close(), root.destroy()))
    root.mainloop()


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--version" in argv:
        print(f"{APP_NAME} {APP_VERSION}")
        return 0
    run_gui()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
