"""Local SQLite storage and transactional CSV import."""
import csv
import io
import json
import re
import sqlite3
from pathlib import Path

from .models import Drink, Order

CSV_FIELDS = ["order_id", "drink_id", "quantity", "arrival_time", "priority"]
ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,40}$")


def integer(value, label, low, high):
    text = str(value).strip()
    if not re.fullmatch(r"[0-9]+", text):
        raise ValueError(f"{label} phải là số nguyên từ {low} đến {high}.")
    result = int(text)
    if not low <= result <= high:
        raise ValueError(f"{label} phải từ {low} đến {high}.")
    return result


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(self.path))
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS drinks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL COLLATE NOCASE UNIQUE,
                seconds INTEGER NOT NULL CHECK(seconds > 0),
                price INTEGER NOT NULL CHECK(price >= 0)
            );
            CREATE TABLE IF NOT EXISTS orders (
                sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                id TEXT NOT NULL UNIQUE,
                drink_id INTEGER NOT NULL,
                drink_name TEXT NOT NULL,
                unit_seconds INTEGER NOT NULL CHECK(unit_seconds > 0),
                quantity INTEGER NOT NULL CHECK(quantity > 0),
                arrival INTEGER NOT NULL CHECK(arrival >= 0),
                priority INTEGER NOT NULL CHECK(priority BETWEEN 1 AND 10)
            );
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        """)
        if not self.db.execute("SELECT 1 FROM settings WHERE key='initialized'").fetchone():
            with self.db:
                self.db.executemany("INSERT INTO drinks(name,seconds,price) VALUES(?,?,?)", [
                    ("Cà phê đen", 60, 25000), ("Cà phê sữa", 90, 30000),
                    ("Latte", 150, 45000), ("Trà đào", 75, 35000),
                    ("Matcha latte", 180, 49000), ("Cappuccino", 140, 45000)])
                self.db.execute("INSERT INTO settings VALUES('initialized','1')")

    def close(self):
        self.db.close()

    def drinks(self):
        return [Drink(*r) for r in self.db.execute("SELECT id,name,seconds,price FROM drinks ORDER BY id")]

    def save_drink(self, name, seconds, price, drink_id=None):
        name = name.strip()
        if not name or len(name) > 80:
            raise ValueError("Tên đồ uống phải có 1–80 ký tự.")
        seconds = integer(seconds, "Thời gian pha", 1, 86400)
        price = integer(price, "Giá bán", 0, 100000000)
        try:
            with self.db:
                if drink_id is None:
                    return self.db.execute("INSERT INTO drinks(name,seconds,price) VALUES(?,?,?)",
                                           (name, seconds, price)).lastrowid
                cur = self.db.execute("UPDATE drinks SET name=?,seconds=?,price=? WHERE id=?",
                                     (name, seconds, price, drink_id))
                if not cur.rowcount:
                    raise ValueError("Đồ uống không còn tồn tại.")
        except sqlite3.IntegrityError:
            raise ValueError("Tên đồ uống đã tồn tại.") from None

    def delete_drink(self, drink_id):
        # Orders keep a snapshot, so historical input is unaffected by menu edits.
        with self.db:
            self.db.execute("DELETE FROM drinks WHERE id=?", (drink_id,))

    def orders(self):
        return [Order(*r) for r in self.db.execute(
            "SELECT id,drink_id,drink_name,unit_seconds,quantity,arrival,priority FROM orders ORDER BY sequence")]

    def make_order(self, order_id, drink_id, quantity, arrival, priority):
        order_id = order_id.strip()
        if not ID_PATTERN.fullmatch(order_id):
            raise ValueError("Mã đơn gồm 1–40 chữ không dấu, chữ số, dấu - hoặc _.")
        drink_id = integer(drink_id, "Mã đồ uống", 1, 2147483647)
        drink = next((d for d in self.drinks() if d.id == drink_id), None)
        if drink is None:
            raise ValueError(f"Đồ uống #{drink_id} không tồn tại trong menu.")
        return Order(order_id, drink.id, drink.name, drink.seconds,
                     integer(quantity, "Số lượng", 1, 100),
                     integer(arrival, "Thời gian đến", 0, 604800),
                     integer(priority, "Độ ưu tiên", 1, 10))

    def _insert(self, order):
        self.db.execute("INSERT INTO orders(id,drink_id,drink_name,unit_seconds,quantity,arrival,priority) VALUES(?,?,?,?,?,?,?)",
                        (order.id, order.drink_id, order.drink_name, order.unit_seconds,
                         order.quantity, order.arrival, order.priority))

    def generation_info(self):
        row = self.db.execute("SELECT value FROM settings WHERE key='generation'").fetchone()
        return json.loads(row[0]) if row else None

    def _clear_generation(self):
        self.db.execute("DELETE FROM settings WHERE key='generation'")

    def replace_orders(self, orders, generation=None):
        """Replace input and its provenance in one transaction; failure rolls back."""
        with self.db:
            self.db.execute("DELETE FROM orders")
            for order in orders:
                self._insert(order)
            self._clear_generation()
            if generation is not None:
                self.db.execute("INSERT INTO settings(key,value) VALUES('generation',?)",
                                (json.dumps(generation, ensure_ascii=False),))

    def add_order(self, order):
        try:
            with self.db:
                self._insert(order)
                self._clear_generation()
        except sqlite3.IntegrityError:
            raise ValueError(f"Mã đơn {order.id} đã tồn tại.") from None

    def remove_orders(self, ids):
        with self.db:
            self.db.executemany("DELETE FROM orders WHERE id=?", [(i,) for i in ids])
            self._clear_generation()

    def clear_orders(self):
        with self.db:
            self.db.execute("DELETE FROM orders")
            self._clear_generation()

    def import_csv(self, path):
        text = Path(path).read_text(encoding="utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames or set(reader.fieldnames) != set(CSV_FIELDS) or len(reader.fieldnames) != len(CSV_FIELDS):
            raise ValueError("CSV cần đúng các cột: " + ", ".join(CSV_FIELDS))
        parsed, errors = [], []
        seen = {o.id for o in self.orders()}
        for row in reader:
            line = reader.line_num
            try:
                if None in row or any(v is None for v in row.values()):
                    raise ValueError("Số cột không đúng.")
                order = self.make_order(row["order_id"], row["drink_id"], row["quantity"],
                                        row["arrival_time"], row["priority"])
                if order.id in seen:
                    raise ValueError(f"Mã đơn {order.id} bị trùng.")
                seen.add(order.id)
                parsed.append(order)
            except ValueError as exc:
                errors.append(f"Dòng {line}: {exc}")
        if errors:
            extra = f"\n… và {len(errors)-8} lỗi khác." if len(errors) > 8 else ""
            raise ValueError("Chưa nhập đơn nào. Hãy sửa CSV:\n" + "\n".join(errors[:8]) + extra)
        if not parsed:
            raise ValueError("CSV không có đơn hàng.")
        with self.db:
            for order in parsed:
                self._insert(order)
            self._clear_generation()
        return len(parsed)


def export_input(path, orders):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(CSV_FIELDS)
        writer.writerows((o.id, o.drink_id, o.quantity, o.arrival, o.priority) for o in orders)


def export_result(path, result):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["algorithm", "order_id", "drink", "quantity", "arrival_s", "nominal_service_s",
                         "start_s", "finish_s", "waiting_s", "turnaround_s", "effective_priority", "batch"])
        for r in result.rows:
            o = r.order
            writer.writerow([result.algorithm, o.id, o.drink_name, o.quantity, o.arrival, o.service,
                             r.start, r.finish, r.waiting, r.turnaround, r.effective_priority, r.batch])
