import tempfile
import threading
import time
import tkinter as tk
import unittest
from pathlib import Path
from unittest.mock import patch

from cafeflow.gui import App
from cafeflow.storage import Store


class GuiWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.temp.cleanup()
            self.skipTest(str(exc))
        self.root.withdraw()
        self.store = Store(Path(self.temp.name) / "test.db")
        self.app = App(self.root, self.store)
        self.root.update()
        self.errors = []
        self.app.error = lambda exc: self.errors.append(str(exc))

    def tearDown(self):
        if hasattr(self, "app"):
            self.root.update_idletasks()
            self.app.close()
        self.temp.cleanup()

    def wait_for_calculation(self):
        deadline = time.monotonic() + 8
        while self.app.calculating and time.monotonic() < deadline:
            self.root.update()
            time.sleep(.01)
        self.assertFalse(self.app.calculating)
        self.assertEqual(self.errors, [])

    def test_generate_300_then_compare_and_invalidate_on_parameter_change(self):
        self.app.random_count.set("300")
        self.app.random_seed.set("42")
        self.app.load_demo()
        self.assertEqual(len(self.store.orders()), 300)
        self.assertEqual(len(self.app.order_tree.get_children()), 300)
        self.app.run_experiment()
        self.wait_for_calculation()
        self.assertEqual(len(self.app.comparison_tree.get_children()), 3)
        self.assertTrue(all(len(r.rows) == 300 for r in self.app.experiment.results))
        self.app.aging.set("60")
        self.assertIsNone(self.app.experiment)
        self.assertEqual(self.app.comparison_tree.get_children(), ())
        self.assertIn("disabled", self.app.export_experiment_button.state())

    def test_invalid_count_does_not_erase_existing_orders(self):
        self.app.random_count.set("1")
        self.app.load_demo()
        original = self.store.orders()
        self.app.random_count.set("0")
        self.app.load_demo()
        self.assertEqual(self.store.orders(), original)
        self.assertEqual(len(self.errors), 1)

    def test_declining_replacement_preserves_orders_and_seed(self):
        self.app.random_count.set("3")
        self.app.random_seed.set("42")
        self.app.load_demo()
        original = self.store.orders()
        self.app.random_count.set("300")
        self.app.random_seed.set("99")
        with patch("cafeflow.gui.messagebox.askyesno", return_value=False):
            self.app.load_demo()
        self.assertEqual(self.store.orders(), original)
        self.assertEqual(self.store.generation_info()["seed"], 42)

    def test_default_random_seed_is_new_on_each_generation(self):
        self.app.random_count.set("3")
        with patch("cafeflow.gui.secrets.randbelow", side_effect=[123, 456]), \
             patch("cafeflow.gui.messagebox.askyesno", return_value=True):
            self.app.load_demo()
            first = self.store.orders()
            self.app.load_demo()
        self.assertEqual(self.store.generation_info()["seed"], 456)
        self.assertNotEqual(self.store.orders(), first)

    def test_background_result_is_discarded_if_inputs_change(self):
        gate = threading.Event()
        received = []
        self.app.start_calculation(lambda: (gate.wait(2), "old")[1], received.append)
        self.app.aging.set("60")
        gate.set()
        self.wait_for_calculation()
        self.assertEqual(received, [])
        self.assertIn("đã đổi", self.app.status.get())


if __name__ == "__main__":
    unittest.main()
