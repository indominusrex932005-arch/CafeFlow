import csv
import tempfile
import unittest
from pathlib import Path

from cafeflow.demo import make_demo
from cafeflow.storage import Store, export_input, export_result
from cafeflow.scheduling import simulate


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name)
        self.store = Store(self.path / "test.db")

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def write_csv(self, text):
        p = self.path / "input.csv"
        p.write_text(text, encoding="utf-8-sig")
        return p

    def test_menu_crud_and_unique_name(self):
        id_ = self.store.save_drink("Test", "30", "1000")
        self.store.save_drink("New", 45, 2000, id_)
        self.assertEqual(next(d for d in self.store.drinks() if d.id == id_).seconds, 45)
        with self.assertRaises(ValueError):
            self.store.save_drink("new", 30, 0)
        self.store.delete_drink(id_)
        self.assertNotIn(id_, [d.id for d in self.store.drinks()])

    def test_menu_change_preserves_order_snapshot(self):
        o = self.store.make_order("A", 1, 2, 0, 5)
        self.store.add_order(o)
        self.store.save_drink("Renamed", 999, 1, 1)
        self.store.delete_drink(1)
        self.assertEqual(self.store.orders()[0], o)

    def test_orders_survive_reopening(self):
        o = self.store.make_order("A", 1, 1, 4, 2)
        self.store.add_order(o)
        other = Store(self.path / "test.db")
        try:
            self.assertEqual(other.orders(), [o])
        finally:
            other.close()

    def test_deleted_menu_does_not_reseed(self):
        for d in self.store.drinks():
            self.store.delete_drink(d.id)
        other = Store(self.path / "test.db")
        try:
            self.assertEqual(other.drinks(), [])
        finally:
            other.close()

    def test_csv_atomic_validation(self):
        p = self.write_csv("order_id,drink_id,quantity,arrival_time,priority\nGOOD,1,1,0,5\nBAD,1,1,-1,5\n")
        with self.assertRaisesRegex(ValueError, "Dòng 3"):
            self.store.import_csv(p)
        self.assertEqual(self.store.orders(), [])

    def test_csv_duplicate_inside_file(self):
        p = self.write_csv("order_id,drink_id,quantity,arrival_time,priority\nA,1,1,0,5\nA,1,1,0,5\n")
        with self.assertRaisesRegex(ValueError, "trùng"):
            self.store.import_csv(p)
        self.assertEqual(self.store.orders(), [])

    def test_csv_duplicate_existing(self):
        self.store.add_order(self.store.make_order("A", 1, 1, 0, 5))
        p = self.write_csv("order_id,drink_id,quantity,arrival_time,priority\nA,1,1,0,5\n")
        with self.assertRaises(ValueError):
            self.store.import_csv(p)
        self.assertEqual(len(self.store.orders()), 1)

    def test_csv_schema_and_unknown_drink(self):
        for text in ["id,drink\nA,1", "order_id,drink_id,quantity,arrival_time,priority\nA,999,1,0,5",
                     "order_id,drink_id,quantity,arrival_time,priority\nA,1,1,0,5,extra",
                     "order_id,drink_id,quantity,arrival_time,priority\nA,1,1,0"]:
            with self.assertRaises(ValueError):
                self.store.import_csv(self.write_csv(text))

    def test_csv_round_trip_and_export_result(self):
        orders = make_demo(self.store)
        p = self.path / "out.csv"
        export_input(p, orders)
        self.assertEqual(self.store.import_csv(p), 120)
        self.assertEqual(self.store.orders(), orders)
        result_path = self.path / "result.csv"
        export_result(result_path, simulate(orders))
        with result_path.open(encoding="utf-8-sig", newline="") as f:
            self.assertEqual(len(list(csv.DictReader(f))), 120)

    def test_demo_deterministic(self):
        self.assertEqual(make_demo(self.store), make_demo(self.store))
        self.assertEqual(len({o.id for o in make_demo(self.store)}), 120)

    def test_validation_limits(self):
        for args in [("A", 1, 0, 0, 5), ("A", 1, 1, -1, 5), ("A", 1, 1, 0, 11),
                     ("A", 1, "1.5", 0, 5), ("Mã có dấu", 1, 1, 0, 5)]:
            with self.assertRaises(ValueError):
                self.store.make_order(*args)


if __name__ == "__main__":
    unittest.main()
