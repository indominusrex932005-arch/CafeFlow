import csv
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from cafeflow.demo import MAX_RANDOM_ORDERS, make_demo
from cafeflow.experiments import compare, export_experiment, input_hash, report_text
from cafeflow.models import Order
from cafeflow.storage import Store


class ExperimentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name)
        self.store = Store(self.path / "test.db")

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def test_generate_300_orders_exact_count_unique_and_valid(self):
        orders = make_demo(self.store, count=300, seed=42)
        self.assertEqual(len(orders), 300)
        self.assertEqual(len({o.id for o in orders}), 300)
        self.assertTrue(all(0 <= o.arrival <= 2400 and 1 <= o.quantity <= 3 and 1 <= o.priority <= 10 for o in orders))
        self.assertEqual(orders, sorted(orders, key=lambda o: o.arrival))

    def test_seed_reproduces_and_new_seed_changes_data(self):
        data = make_demo(self.store, 300, seed=12345)
        self.assertEqual(data, make_demo(self.store, 300, seed=12345))
        self.assertNotEqual(data, make_demo(self.store, 300, seed=12346))

    def test_count_boundaries_and_validation(self):
        self.assertEqual(len(make_demo(self.store, 1)), 1)
        self.assertEqual(len(make_demo(self.store, MAX_RANDOM_ORDERS)), MAX_RANDOM_ORDERS)
        for count in (0, -1, MAX_RANDOM_ORDERS + 1, "", "300.5", "hello"):
            with self.assertRaises(ValueError):
                make_demo(self.store, count)
        for seed in (-1, 2147483648, "abc"):
            with self.assertRaises(ValueError):
                make_demo(self.store, 300, seed)

    def test_compare_same_300_input_once_per_algorithm(self):
        orders = make_demo(self.store, 300)
        original = list(orders)
        experiment = compare(orders)
        self.assertEqual(len(experiment.results), 3)
        for result in experiment.results:
            self.assertEqual(len(result.rows), 300)
            self.assertEqual({r.order for r in result.rows}, set(orders))
            self.assertTrue(all(r.waiting >= 0 for r in result.rows))
            self.assertTrue(all(a.finish <= b.start for a, b in zip(result.segments, result.segments[1:])))
        self.assertEqual(orders, original)

    def test_generation_metadata_persists_and_manual_changes_clear(self):
        orders = make_demo(self.store, 300, 42)
        self.store.replace_orders(orders, {"seed": 42, "count": 300})
        other = Store(self.path / "test.db")
        try:
            self.assertEqual(other.generation_info()["seed"], 42)
            self.assertEqual(len(other.orders()), 300)
        finally:
            other.close()
        self.store.add_order(self.store.make_order("MANUAL", 1, 1, 0, 5))
        self.assertIsNone(self.store.generation_info())

    def test_replacement_rolls_back_on_duplicate(self):
        orders = make_demo(self.store, 3, 42)
        self.store.replace_orders(orders, {"seed": 42})
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.replace_orders([orders[0], orders[0]], {"seed": 99})
        self.assertEqual(self.store.orders(), orders)
        self.assertEqual(self.store.generation_info(), {"seed": 42})

    def test_export_evidence_has_300_rows_per_algorithm_and_matching_hash(self):
        experiment = compare(make_demo(self.store, 300, 42), generation={"seed": 42, "count": 300})
        folder = export_experiment(self.path / "evidence", experiment)
        metadata = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(metadata["input_sha256"], input_hash(experiment.orders))
        self.assertEqual(metadata["order_count"], 300)
        self.assertEqual(len(json.loads((folder / "input_snapshot.json").read_text(encoding="utf-8"))), 300)
        for name in ("result_fcfs.csv", "result_sjf.csv", "result_priority.csv"):
            with (folder / name).open(encoding="utf-8-sig", newline="") as f:
                self.assertEqual(len(list(csv.DictReader(f))), 300)
        with (folder / "summary.csv").open(encoding="utf-8-sig", newline="") as f:
            self.assertEqual(len(list(csv.DictReader(f))), 3)
        report = (folder / "BAO_CAO_KET_QUA.md").read_text(encoding="utf-8")
        self.assertIn("300 đơn", report)
        self.assertIn("seed **42**", report)
        self.assertIn(input_hash(experiment.orders), report)
        with self.assertRaises(FileExistsError):
            export_experiment(folder, experiment)

    def test_zero_wait_baseline_has_no_divide_by_zero(self):
        orders = [Order("A", 1, "Coffee", 10, 1, 100, 5)]
        experiment = compare(orders)
        self.assertIn("không tính tỷ lệ", report_text(experiment))
        export_experiment(self.path / "one", experiment)

    def test_empty_data_is_not_an_experiment(self):
        with self.assertRaises(ValueError):
            compare([])

    def test_hash_includes_order_snapshot_and_fifo_input_order(self):
        orders = make_demo(self.store, 3)
        self.assertNotEqual(input_hash(orders), input_hash(list(reversed(orders))))
        changed = [Order(o.id, o.drink_id, o.drink_name, o.unit_seconds + 1, o.quantity, o.arrival, o.priority) for o in orders]
        self.assertNotEqual(input_hash(orders), input_hash(changed))


if __name__ == "__main__":
    unittest.main()
